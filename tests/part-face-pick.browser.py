#!/usr/bin/env python3
"""Face-level highlight and selection filters in a real browser."""
import json
import math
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
with socket.socket() as sock:
    sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
url=f'http://127.0.0.1:{port}/'
server=subprocess.Popen([sys.executable,str(ROOT/'tools/serve.py'),'--port',str(port)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
    for _ in range(100):
        try:urllib.request.urlopen(url+'api/capabilities',timeout=1);break
        except OSError:time.sleep(.05)
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH','/usr/bin/chromium'),headless=True,args=['--no-sandbox'])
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
            page.evaluate('''()=>{
              const doc=axion.doc;doc.entities=[];doc.byId=new Map();
              axion.doc.part={version:1,parameters:[],sketches:[],features:[
                {id:'plate',type:'box',params:{width:20,depth:20,height:10}}],rollbackIndex:null};
              axion.part=null;axion.partDoc=null;axion.partBodyIds=[];
            }''')
            action('part-rebuild');page.wait_for_timeout(600)
            assert page.evaluate('axion.doc.entities.some(e=>e.solid)')
            assert page.evaluate('axion.doc.entities.find(e=>e.solid).solid.triangleFaces.length>0')
        test('rebuilt body carries a triangle-to-face map',setup)

        def face_pick_and_highlight():
            action('part-select-face')
            assert page.evaluate('axion.selectionKind')=='face'
            page.evaluate('axion.camera.setView("top");axion.camera.zoom=0.8;axion.camera.update();axion.invalidate()')
            page.wait_for_timeout(200)
            page.mouse.move(*screen([10,10,10]));page.wait_for_timeout(120)
            assert page.evaluate('axion.hoverFace') is not None
            expected_face=page.evaluate('axion.hoverFace')
            assert page.evaluate('axion.hoverBodyId')==page.evaluate('axion.doc.entities.find(e=>e.solid).id')
            page.mouse.click(*screen([10,10,10]));page.wait_for_timeout(100)
            assert page.evaluate('axion.doc.selection.size')==1
            ref=page.evaluate('axion.partSelectedRef')
            assert ref and ref['kind']=='face' and ref['index']==expected_face,ref
        test('hovering a shaded face highlights only that face and click selects its body',face_pick_and_highlight)

        def filters():
            for kind in ('body','edge','vertex'):
                action('part-select-'+kind)
                assert page.evaluate('axion.selectionKind')==kind
            action('part-select-body')
            assert page.evaluate('axion.selectionKind')=='body'
        test('body, face, edge and vertex selection filters are installed',filters)
finally:
    server.terminate();server.wait(timeout=10)
    with open(OUT/'part-face-pick-browser-results.json','w') as handle:
        json.dump({'suite':'part face picking browser workflow','passed':sum(r['status']=='passed' for r in results),
                   'failed':sum(r['status']=='failed' for r in results),'tests':results},handle,indent=2)
    print('Part face pick:',sum(r['status']=='passed' for r in results),'passed;',sum(r['status']=='failed' for r in results),'failed')
