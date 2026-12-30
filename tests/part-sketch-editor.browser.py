#!/usr/bin/env python3
"""Dedicated part sketch editor driven through the real browser UI."""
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

        def create_and_edit():
            action('part-new');page.wait_for_timeout(300)
            page.evaluate("axion.setRibbonWorkspace('MODEL')");page.locator('[data-ribbon="PART"]').click()
            page.locator('#ribbon [data-action="part-sketch"]').click()
            page.wait_for_timeout(200)
            assert page.locator('#modal').evaluate('(e)=>e.open')
            assert page.locator('#psk-entities').count()==1
            page.locator('[data-sketch-add="rectangle"]').click()
            page.locator('[data-sketch-add="circle"]').click()
            assert page.locator('#psk-entities .psk-row').count()==2
            page.locator('#modal [name="e1_r"]').fill('5')
            page.locator('#modal [name="new-constraint"]').select_option('radius')
            page.locator('[data-sketch-add-c]').click()
            page.locator('[data-sketch-dimension]').click()
            page.locator('[data-sketch-solve]').click()
            page.locator('#modal-submit').click()
            page.wait_for_timeout(1200)
            assert page.evaluate('axion.part.sketches.length')==1
            assert page.evaluate('axion.part.sketches[0].entities.length')==2
            assert page.evaluate('axion.part.parameters.some(p=>p.name==="d1")')
        test('sketch editor adds geometry, dimensions and solves it',create_and_edit)

        def extrude_edited_sketch():
            page.evaluate("axion.setRibbonWorkspace('MODEL')");page.locator('[data-ribbon="PART"]').click()
            page.locator('#ribbon [data-action="part-extrude"]').click()
            page.locator('#command-panel [name="cp-live"]').uncheck()
            page.locator('#modal [name="sketch"]').select_option('sk1')
            page.locator('#modal [name="distance"]').fill('10')
            page.locator('#modal-submit').click()
            page.wait_for_timeout(2500)
            assert page.evaluate('axion.part.features.length')==1
            volume=page.evaluate('axion.doc.entities.filter(e=>e.solid).map(e=>e.solid.volume)[0]')
            assert abs(volume-(40*25-math.pi*25)*10)<1.0,(volume,40*25*10-250*math.pi)
        test('edited sketch extrudes directly into a native body',extrude_edited_sketch)
finally:
    server.terminate();server.wait(timeout=10)
    with open(OUT/'part-sketch-editor-browser-results.json','w') as handle:
        json.dump({'suite':'dedicated part sketch editor browser workflow','passed':sum(r['status']=='passed' for r in results),
                   'failed':sum(r['status']=='failed' for r in results),'tests':results},handle,indent=2)
    print('Part sketch editor browser:',sum(r['status']=='passed' for r in results),'passed;',sum(r['status']=='failed' for r in results),'failed')
