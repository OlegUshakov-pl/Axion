#!/usr/bin/env python3
"""Real browser test for the parametric part ribbon, docked panel and rebuild path."""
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
        def submit(fields=None):
            fields = fields or {}
            for key,value in fields.items():
                el=page.locator('#modal [name="'+key+'"]')
                if isinstance(value,bool):el.set_checked(value)
                elif el.evaluate('(e)=>e.tagName')=='SELECT':el.select_option(str(value))
                else:el.fill(str(value))
            page.locator('#modal-submit').click();page.wait_for_timeout(2500)
            if page.locator('#modal-error').is_visible():raise AssertionError(page.locator('#modal-error').inner_text())
        def near(expr,x,tol=1e-3):
            value=page.evaluate(expr);assert abs(value-x)<=tol,(expr,value,x)
        body_volume='axion.doc.entities.filter(e=>e.solid).map(e=>e.solid.volume)[0]'

        def part_tab_and_new():
            page.evaluate("axion.setRibbonWorkspace('MODEL')");page.locator('[data-ribbon="PART"]').click()
            assert page.locator('#ribbon [data-action="part-extrude"]').count()==1
            assert page.locator('#ribbon [data-action="part-hole"]').count()==1
            action('part-new');page.wait_for_timeout(300)
            assert page.evaluate('!!axion.doc.part')
            assert page.evaluate('axion.part.features.length')==0
        test('PART ribbon starts a new parametric part',part_tab_and_new)

        def profiles():
            # Scripted fixture: the same closed profile a user draws with RECTANG and CIRCLE.
            page.evaluate('''()=>{
              const doc=axion.doc;doc.entities=[];doc.byId=new Map();
              doc.add({id:'sk-rect',type:'POLYLINE',points:[[0,0,0],[60,0,0],[60,40,0],[0,40,0]],closed:true,layer:doc.currentLayer});
              doc.add({id:'sk-circle',type:'CIRCLE',center:[30,20,0],radius:4,layer:doc.currentLayer});
              doc.selection=new Set(['sk-rect','sk-circle']);axion.selectionChanged();
              axion.part.parameters=[{name:'w',expression:60},{name:'h',expression:40},{name:'r',expression:4}];
              axion.doc.part=axion.part.serialize();
            }''')
            page.evaluate("axion.setRibbonWorkspace('MODEL')");page.locator('[data-ribbon="PART"]').click()
            page.locator('#ribbon [data-action="part-extrude"]').click()
            page.locator('#command-panel [name="cp-live"]').uncheck()
            submit({'distance':'10','operation':'new'})
            assert page.evaluate('axion.part.features.length')==1
            assert page.evaluate('axion.doc.entities.some(e=>e.solid)')
            near(body_volume,60*40*10-math.pi*16*10,0.05)
        test('selected profiles become a sketch and extrude into a native body',profiles)

        def parameter_edit():
            page.evaluate('''()=>{
              const part=axion.part,sketch=part.sketches[0];
              for(const e of sketch.entities){
                if(e.type==='POLYLINE')e.points=e.points.map(p=>[p[0]===60?'w':p[0],p[1]===40?'h':p[1],0]);
                if(e.type==='CIRCLE'){e.center=['w/2','h/2',0];e.radius='r';}
              }
              axion.doc.part=part.serialize();
            }''')
            action('part-rebuild');page.wait_for_timeout(1000)
            near(body_volume,60*40*10-math.pi*16*10,0.05)
            action('part-parameters')
            # The parameters panel uses row-indexed expression fields; w is row 0.
            submit({'expression0':'100'})
            near(body_volume,100*40*10-math.pi*16*10,0.05)
        test('part parameter dialog edits a dimension and rebuilds the body',parameter_edit)

        def hole_feature():
            action('part-hole')
            page.locator('#command-panel [name="cp-live"]').uncheck()
            submit({'diameter':'8','depth':'10','type':'simple','headDiameter':'16','headDepth':'2'})
            assert page.evaluate('axion.part.features.length')==2
            near(body_volume,100*40*10-math.pi*16*10-math.pi*16*10,0.1)
        test('part hole panel adds a native cut feature',hole_feature)

        def timeline_tree_and_edit():
            assert page.locator('#timeline .timeline-item[data-feature]').count()==2
            names=page.locator('#timeline .timeline-item[data-feature] span').all_inner_texts()
            assert 'Extrude' in names and 'Hole' in names,names
            assert page.locator('#timeline [data-part-feature-action="suppress"]').count()==2
            tree=page.locator('#explorer-list').inner_text()
            for label in ['Bodies','Sketches','Work planes','Parameters']:
                assert label in tree,tree
            page.locator('#timeline .timeline-item[data-feature="f2"]').dblclick()
            assert page.locator('#modal').evaluate('(e)=>e.open')
            assert 'Edit' in page.locator('#modal-title').inner_text()
            page.evaluate('axion.closeDialog()')
        test('timeline and browser tree are driven by the part feature list',timeline_tree_and_edit)

        def undo_redo_features():
            action('part-undo');page.wait_for_timeout(600)
            assert page.evaluate('axion.part.features.length')==1
            near(body_volume,100*40*10-math.pi*16*10,0.1)
            action('part-redo');page.wait_for_timeout(600)
            assert page.evaluate('axion.part.features.length')==2
            near(body_volume,100*40*10-math.pi*16*10-math.pi*16*10,0.1)
        test('part undo and redo cover feature-list edits',undo_redo_features)
        def rename_feature():
            page.locator('#timeline .timeline-item[data-feature="f1"]').click()
            assert page.locator('#timeline .timeline-item[data-feature="f1"].selected').count()==1
            assert page.locator('#timeline [data-part-feature-action="rename"][data-feature="f1"]').count()==1
            page.locator('#timeline [data-part-feature-action="rename"][data-feature="f1"]').click()
            submit({'name':'Base extrude'})
            assert page.evaluate('axion.part.feature("f1").name')=='Base extrude'
            names=page.locator('#timeline .timeline-item[data-feature="f1"] span').all_inner_texts()
            assert 'Base extrude' in names,names
            assert page.evaluate('axion.part.features.length')==2
            near(body_volume,100*40*10-math.pi*16*10-math.pi*16*10,0.1)
        test('feature tree clicks select and rename without a geometry change',rename_feature)
finally:
    server.terminate();server.wait(timeout=10)
    with open(OUT/'part-browser-results.json','w') as handle:
        json.dump({'suite':'parametric part browser workflow','passed':sum(r['status']=='passed' for r in results),
                   'failed':sum(r['status']=='failed' for r in results),'tests':results},handle,indent=2)
    print('Part browser:',sum(r['status']=='passed' for r in results),'passed;',sum(r['status']=='failed' for r in results),'failed')
