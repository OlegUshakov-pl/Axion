#!/usr/bin/env python3
"""Parametric sketch controls exercised with real browser actions and native geometry."""
import json
import os
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parent.parent;OUT=ROOT/'tests/results';OUT.mkdir(exist_ok=True)
results=[];errors=[]
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH','/usr/bin/chromium'),headless=True,args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1600,'height':1000},accept_downloads=True);page.on('pageerror',lambda e:errors.append(str(e)));page.set_default_timeout(10000)
    if os.environ.get('AXION_TEST_URL'):page.goto(os.environ['AXION_TEST_URL'],wait_until='domcontentloaded')
    else:page.set_content((ROOT/'Axion.html').read_text(encoding='utf-8'),wait_until='domcontentloaded')
    page.wait_for_function('document.documentElement.dataset.ready==="true"')
    def test(name,fn):
        before=len(errors)
        try:fn();assert len(errors)==before,errors[before:];results.append({'name':name,'status':'passed'});print('PASS',name,flush=True)
        except Exception as e:traceback.print_exc();results.append({'name':name,'status':'failed','error':str(e)});page.evaluate('axion.closeDialog();axion.cancel(false)')
    def action(x):page.evaluate('(id)=>axion.run(id)',x)
    def make_demo():
        # The constraint-demo ribbon command was removed; build the same
        # fully constrained rectangle through the public JS API instead.
        page.evaluate("""(()=>{const d=new Axion.Drawing('Parametric bracket profile');d.currentLayer=d.layers[0].id;d.transaction('Create parametric rectangle',()=>{const e=d.add({type:'POLYLINE',closed:true,points:[[0,0,0],[100,0,0],[100,60,0],[0,60,0]]});const st=Axion.Constraints.state(d,true);st.parameters=[{name:'Width',expression:'100'},{name:'Height',expression:'Width * 0.6'}];const ref=(p,segment=0)=>({entity:e.id,point:p,segment});let k=0;const add=(type,a,b,value,target)=>st.constraints.push({id:'demo'+(++k),type,a,...(b?{b}:{}),...(value!=null?{value}:{}),...(target?{target}:{})});add('fixed',ref(0),null,null,[0,0]);add('horizontal',ref(0,0));add('vertical',ref(1,1));add('horizontal',ref(2,2));add('vertical',ref(3,3));add('distance-x',ref(0),ref(1),'Width');add('distance-y',ref(0),ref(3),'Height');});axion.addDocument(d);axion.setView('top');axion.fit(false);})()""")
    def fill(fields):
        for key,value in fields.items():
            el=page.locator('#modal [name="'+key+'"]')
            if isinstance(value,bool):el.set_checked(value)
            elif el.evaluate('(e)=>e.tagName')=='SELECT':el.select_option(str(value))
            else:el.fill(str(value))
    def submit(fields=None):
        fields = fields or {}
        fill(fields);page.locator('#modal-submit').click();page.wait_for_timeout(60);assert not page.locator('#modal-error').is_visible(),page.locator('#modal-error').inner_text()
    def near(expr,x):v=page.evaluate(expr);assert abs(v-x)<1e-4,(expr,v,x)
    def demo():
        page.locator('[data-ribbon="SKETCH"]').click();make_demo();near('axion.doc.entities[0].points[1][0]',100);assert page.evaluate('axion.doc.constraintReport.degreesOfFreedom')==0
    test('Parametric example created via JS API is genuinely constrained',demo)
    def resize():
        page.locator('#ribbon [data-action="parameter-edit"]').click();submit({'expression0':'160'});near('axion.doc.entities[0].points[1][0]',160);near('axion.doc.entities[0].points[2][1]',96)
    test('parameter dialog resizes geometry and evaluates dependent expressions',resize)
    def undo():action('undo');near('axion.doc.entities[0].points[1][0]',100);action('redo');near('axion.doc.entities[0].points[1][0]',160)
    test('undo and redo retain equations and matching geometry',undo)
    def conflict():
        action('constraint-manage');fill({'value5':'20'});page.locator('#modal-submit').click();page.wait_for_timeout(60)
        # Width is replaced by 20; dependent Height still follows Width parameter 160.
        assert not page.locator('#modal-error').is_visible();near('axion.doc.entities[0].points[1][0]',20);action('undo')
        action('parameter-edit');fill({'expression0':'Height'});page.locator('#modal-submit').click();assert 'cycle' in page.locator('#modal-error').inner_text();near('axion.doc.entities[0].points[1][0]',160);page.evaluate('axion.closeDialog()')
    test('constraint expression editing works and cyclic parameters roll back',conflict)
    def suppress():
        action('constraint-manage');submit({'suppress5':True});assert page.evaluate('axion.doc.constraintReport.degreesOfFreedom')==1;action('undo')
    test('constraint manager suppresses a dimension and restores it with undo',suppress)
    def toggle():action('constraint-toggle');assert not page.evaluate('axion.doc.production.parametric.enabled');action('constraint-toggle');assert page.evaluate('axion.doc.production.parametric.enabled')
    test('constraint enable switch retains and reenables the sketch equations',toggle)
    def report():action('constraint-solve');assert 'fully-constrained' in page.locator('#modal').inner_text();submit()
    test('solver report displays actual local degrees of freedom',report)
    def persist():
        with page.expect_download() as dl:action('save-legacy')
        data=json.loads(Path(dl.value.path()).read_text(encoding='utf-8'));assert data['production']['parametric']['parameters'][0]['expression']=='160';assert len(data['production']['parametric']['constraints'])==7
    test('project download contains solved geometry, parameters and constraints',persist)
    def units():action('units');submit({'units':'cm','convert':True});near('axion.doc.entities[0].points[1][0]',16);assert page.evaluate('axion.doc.production.parametric.units')=='mm';action('undo')
    test('unit dialog physically converts a constrained drawing without changing its design',units)
    def add():
        action('constraint-clear');submit();action('gc-horizontal');page.wait_for_timeout(80);assert not page.locator('#modal').evaluate('(e)=>e.open');page.evaluate('axion.acceptPoint([50,0,0])');page.wait_for_timeout(80);cons=page.evaluate('axion.doc.production.parametric.constraints');assert len(cons)==1 and cons[0]['type']=='horizontal'
    test('geometric constraint button applies immediately from selection',add)
    def delete():
        action('constraint-manage');submit({'delete0':True});assert len(page.evaluate('axion.doc.production.parametric.constraints'))==0;action('undo');assert len(page.evaluate('axion.doc.production.parametric.constraints'))==1
    test('constraint manager deletion is atomic and undoable',delete)
    def retry():
        # Constrain buttons start a pick tool (no form): press the button,
        # then pick the segment point in the viewport.
        page.evaluate('axion.closeDialog()');make_demo()
        action('gc-horizontal');page.wait_for_timeout(80)
        assert not page.locator('#modal').evaluate('(e)=>e.open');assert page.evaluate('axion.tool && axion.tool.id')=='gc-pick';assert len(page.evaluate('axion.doc.production.parametric.constraints'))==7
        page.evaluate('axion.acceptPoint([50,0,0])');page.wait_for_timeout(80)
        assert not page.locator('#modal').evaluate('(e)=>e.open');cons=page.evaluate('axion.doc.production.parametric.constraints');assert len(cons)==8 and cons[-1]['type']=='horizontal'
    test('constraint buttons start pick tool and apply on pick',retry)
    def clipboard():
        page.evaluate('axion.doc.selection=new Set([axion.doc.entities[0].id]);axion.selectionChanged();axion.copyClipboard()');action('new');action('paste')
        page.evaluate("(t)=>axion.executeCommand(t).catch(error=>axion.fail(error))",'0,0');page.wait_for_timeout(80)
        assert len(page.evaluate('axion.doc.production.parametric.constraints'))==8;near('axion.doc.entities[0].points[1][0]-axion.doc.entities[0].points[0][0]',100)
    test('normal clipboard UI transfers matching equations and parameters into a new drawing',clipboard)
    make_demo();page.evaluate('axion.setRibbon("SKETCH");axion.fit(false)');page.screenshot(path=str(OUT/'parametric-sketch.png'));browser.close()
failed=sum(t['status']=='failed' for t in results);(OUT/'constraints-browser-results.json').write_text(json.dumps({'passed':len(results)-failed,'failed':failed,'javascript_errors':errors,'tests':results},indent=2)+'\n');print(f'Constraint browser: {len(results)-failed}/{len(results)} passed; JS errors: {errors}');raise SystemExit(bool(failed or errors))
