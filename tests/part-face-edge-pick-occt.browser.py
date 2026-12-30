#!/usr/bin/env python3
"""Regression test (TASK-3, Part D): on a parallelepiped (rectangle sketch +
Extrude), faces and edges are selected separately; body mode selects the body.
Uses direct K.Commands / API calls (not the command line). Requires OCCT.
"""
import json
import os
import socket
import subprocess
import sys
import time
import traceback
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parent.parent
OUT=ROOT/'tests/results';OUT.mkdir(exist_ok=True)
results=[];errors=[]

def _occt_usable() -> bool:
    try:
        import OCP  # noqa: F401
    except ImportError:
        return False
    return True

if not _occt_usable():
    print('SKIP part-face-edge-pick-occt: optional OCCT kernel not installed; cannot verify B-rep picking')
    with open(OUT/'part-face-edge-pick-occt-browser-results.json','w') as handle:
        json.dump({'suite':'part face/edge picking (OCCT)','passed':0,'failed':0,'skipped':1,
                   'tests':[],'reason':'optional OCCT kernel not installed'},handle,indent=2)
    sys.exit(0)

with socket.socket() as sock:
    sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
url=f'http://127.0.0.1:{port}/'
server=subprocess.Popen([sys.executable,str(ROOT/'tools/serve.py'),'--port',str(port)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
    for _ in range(100):
        try:urllib.request.urlopen(url+'api/capabilities',timeout=1);break
        except OSError:time.sleep(.05)
    chromium=os.environ.get('CHROMIUM_PATH','/usr/bin/chromium')
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=chromium,headless=True,args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':1600,'height':1000},accept_downloads=True)
        page.on('pageerror',lambda e:errors.append(str(e)));page.set_default_timeout(65000)
        page.goto(url,wait_until='domcontentloaded');page.wait_for_function('document.documentElement.dataset.ready==="true"')

        def test(name,fn):
            before=len(errors)
            try:fn();assert len(errors)==before,errors[before:];results.append({'name':name,'status':'passed'});print('PASS',name,flush=True)
            except Exception as e:traceback.print_exc();results.append({'name':name,'status':'failed','error':str(e)});page.evaluate('axion.closeDialog();axion.cancel(false)')

        def action(x):page.evaluate('(id)=>axion.run(id)',x)

        def screen(point):
            q=page.evaluate('(p)=>axion.camera.project(p)',point)
            r=page.locator('#viewport').bounding_box()
            return (r['x']+q[0],r['y']+q[1])

        def setup():
            w,h,d=20.0,20.0,10.0
            page.evaluate('''([w,h,d])=>{
              const doc=axion.doc;doc.entities=[];doc.byId=new Map();
              axion.doc.part={version:1,parameters:[],sketches:[
                {id:'sketch1',name:'Sketch1',plane:{type:'origin_xy'},entities:[
                  {id:'e1',type:'LINE',points:[[0,0,0],[w,0,0]]},
                  {id:'e2',type:'LINE',points:[[w,0,0],[w,h,0]]},
                  {id:'e3',type:'LINE',points:[[w,h,0],[0,h,0]]},
                  {id:'e4',type:'LINE',points:[[0,h,0],[0,0,0]]},
                ],constraints:[],dimensions:[]}
              ],features:[
                {id:'sketch1',type:'sketch',name:'Sketch1',params:{sketch:'sketch1'}},
                {id:'extrude1',type:'extrude',name:'Extrude1',params:{sketch:'sketch1',profile:0,distance:d,vector:[0,0,d],direction:'one',operation:'new'}}
              ],rollbackIndex:null};
              axion.part=null;axion.partDoc=null;axion.partBodyIds=[];
            }''',[w,h,d])
            action('part-rebuild');page.wait_for_timeout(1500)
            assert page.evaluate('axion.doc.entities.some(e=>e.solid)'), 'no solid produced'
            n = page.evaluate('axion.doc.entities.find(e=>e.solid).solid.faces.length')
            assert n == 6, f'expected 6 faces, got {n}'
            m = page.evaluate('axion.doc.entities.find(e=>e.solid).solid.edges.length')
            assert m == 12, f'expected 12 edges, got {m}'
            assert page.evaluate('(axion.doc.entities.find(e=>e.solid).solid.triangleFaces||[]).length>0'), 'no triangleFaces'
            assert page.evaluate('(axion.doc.entities.find(e=>e.solid).solid.edgePolylines||[]).length')==12, 'no 12 edgePolylines'

        test('parallelepiped rebuilt from rectangle sketch + extrude',setup)

        def face_pick():
            setup()
            action('part-select-face');assert page.evaluate('axion.selectionKind')=='face'
            page.evaluate('axion.camera.setView("top");axion.camera.zoom=0.8;axion.camera.update();axion.invalidate()')
            page.wait_for_timeout(200)
            page.mouse.click(*screen([10,10,10]));page.wait_for_timeout(120)
            ref=page.evaluate('axion.partSelectedRef')
            assert ref, 'no selection ref'
            assert ref['kind']=='face', ref
            assert ref.get('id') or ref.get('fingerprint') or ref.get('index') is not None, ref
            assert page.evaluate('axion.doc.selection.size')==1
            body_id=page.evaluate('axion.doc.entities.find(e=>e.solid).id')
            assert ref['entity']==body_id
            assert page.evaluate('[...axion.doc.selection]')==[body_id]
        test('face filter click picks one face, not whole body',face_pick)

        def edge_pick():
            setup()
            action('part-select-edge');assert page.evaluate('axion.selectionKind')=='edge'
            page.evaluate('axion.camera.setView("top");axion.camera.zoom=0.8;axion.camera.update();axion.invalidate()')
            page.wait_for_timeout(200)
            # find a screen point on an actual edge: project midpoint of an edge polyline
            target=page.evaluate('''()=>{const s=axion.doc.entities.find(e=>e.solid).solid;
                const lines=s.edgePolylines||[]; if(!lines.length)return null;
                let best=lines[0],bi=0;
                // prefer an edge on the top face (all points z==max) for top view visibility
                const zmax=Math.max(...lines.flat().map(p=>p[2]||0));
                const top=lines.find(L=>(L[0][2]||0)===zmax&&(L[1]?(L[1][2]||0):0)===zmax);
                const chosen=top||lines[0];
                const n=chosen.length-1; const p=chosen[Math.floor(n/2)]||chosen[0];
                return p;}''')
            assert target, 'no edge polyline available'
            point=screen(target)
            page.mouse.click(*point);page.wait_for_timeout(120)
            ref=page.evaluate('axion.partSelectedRef')
            assert ref, 'no selection ref'
            assert ref['kind']=='edge', ref
            assert ref.get('id') or ref.get('fingerprint') or ref.get('index') is not None, ref
            body_id=page.evaluate('axion.doc.entities.find(e=>e.solid).id')
            assert ref['entity']==body_id
            assert page.evaluate('axion.doc.selection.size')==1
        test('edge filter click picks an edge, not whole body',edge_pick)

        def edge_pick_midpoint_correct_edge():
            """Regression (TASK-3, Part B/C): point-to-segment. Clicking the
            *midpoint* of a straight edge picks THAT edge, not a neighbour
            sharing an endpoint. Unambiguous FRONT view."""
            setup()
            action('part-select-edge');page.wait_for_timeout(80)
            page.evaluate('axion.camera.setView("front");axion.camera.zoom=0.8;axion.camera.update();axion.invalidate()');page.wait_for_timeout(200)
            w=20.0;h=20.0;d=10.0
            a=[0,0,d]; b=[w,0,d]; mid=[w/2,0,d]
            match=page.evaluate('''([a,b])=>{const s=axion.doc.entities.find(e=>e.solid).solid;
                const eps=1e-6; const eq=(x,y)=>Math.hypot(x[0]-y[0],x[1]-y[1],x[2]-y[2])<eps;
                for(let i=0;i<(s.edgePolylines||[]).length;i++){const L=s.edgePolylines[i];if(L.length<2)continue;
                    if((eq(L[0],a)&&eq(L[1],b))||(eq(L[0],b)&&eq(L[1],a)))return i;}return -1;}''',[a,b])
            assert match >= 0, 'target straight edge not found in edgePolylines'
            target_edge_id=page.evaluate('(i)=>axion.doc.entities.find(e=>e.solid).solid.edges[i]?.id',match)
            pt=screen(mid);page.mouse.click(*pt);page.wait_for_timeout(120)
            ref=page.evaluate('axion.partSelectedRef')
            assert ref and ref['kind']=='edge', ref
            assert ref['id']==target_edge_id, f"midpoint must pick correct edge; want {target_edge_id} got {ref.get('id')}; match={match}"
        test('edge midpoint picks correct edge (point-to-segment), not neighbour sharing endpoint',edge_pick_midpoint_correct_edge)

        def body_pick():
            setup()
            action('part-select-body');assert page.evaluate('axion.selectionKind')=='body'
            page.evaluate('axion.camera.setView("top");axion.camera.zoom=0.8;axion.camera.update();axion.invalidate()')
            page.wait_for_timeout(200)
            page.mouse.click(*screen([10,10,10]));page.wait_for_timeout(120)
            ref=page.evaluate('axion.partSelectedRef')
            assert ref is None, ref
            sel=page.evaluate('[...axion.doc.selection]')
            body_id=page.evaluate('axion.doc.entities.find(e=>e.solid).id')
            assert sel==[body_id], (sel, body_id)
        test('body filter click picks the body',body_pick)
finally:
    server.terminate();server.wait(timeout=10)
    with open(OUT/'part-face-edge-pick-occt-browser-results.json','w') as handle:
        json.dump({'suite':'part face/edge picking (OCCT)','passed':sum(r['status']=='passed' for r in results),
                   'failed':sum(r['status']=='failed' for r in results),'tests':results},handle,indent=2)
    print('Part face/edge pick OCCT:',sum(r['status']=='passed' for r in results),'passed;',sum(r['status']=='failed' for r in results),'failed')

if sum(r['status']=='failed' for r in results):
    sys.exit(1)
