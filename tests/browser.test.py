#!/usr/bin/env python3
"""Browser integration tests with real mouse/keyboard interaction.
Requires Python Playwright and Chromium. Set AXION_TEST_URL to test a server;
otherwise this loads the standalone document via set_content (Canvas fallback).
No browser security settings or administrator policies are changed.
"""
import json
import math
import os
import sys
import time
import traceback
import zipfile
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parent.parent
OUT=ROOT/'tests/results'
OUT.mkdir(exist_ok=True)
results=[]

with sync_playwright() as p:
    executable=os.environ.get('CHROMIUM_PATH','/usr/bin/chromium')
    browser=p.chromium.launch(executable_path=executable,headless=True,args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1600,'height':1000},device_scale_factor=1,accept_downloads=True)
    page.set_default_timeout(6000)
    errors=[]
    page.on('pageerror',lambda error:errors.append(str(error)))
    url=os.environ.get('AXION_TEST_URL')
    if url:page.goto(url,wait_until='domcontentloaded')
    else:page.set_content((ROOT/'Axion.html').read_text(encoding='utf-8'),wait_until='domcontentloaded')
    page.wait_for_function('document.documentElement.dataset.ready === "true"',timeout=30000)

    def test(name,fn):
        before=len(errors)
        try:
            detail=fn()
            assert len(errors)==before,errors[before:]
            results.append({'name':name,'status':'passed','detail':detail})
            print('PASS',name,flush=True)
        except Exception as exc:
            results.append({'name':name,'status':'failed','error':str(exc)})
            print('FAIL',name,repr(exc),flush=True)
            page.screenshot(path=str(OUT/f'failure-{len(results)}.png'))
            traceback.print_exc(limit=2)
            page.evaluate("axion.closeDialog();document.getElementById('command-palette').close();axion.cancel(false)")

    def state(expression):return page.evaluate(expression)
    def eq(actual,expected):assert actual==expected,(actual,expected)
    def near(actual,expected,eps=1e-5):assert abs(actual-expected)<eps,(actual,expected)
    def command(text):
        page.evaluate("(t)=>axion.executeCommand(t).catch(error=>axion.fail(error))",text)
        page.wait_for_timeout(90)
    def action(name):
        page.evaluate('(id)=>axion.run(id)',name)
        page.wait_for_timeout(80)
    def fresh():
        page.evaluate("axion.closeDialog();axion.cancel(false);axion.docs=[axion.doc];axion.run('new');axion.settings.osnap=false;axion.settings.snap=false;axion.settings.ortho=false;axion.settings.polar=false;axion.defaults.textHeight=5;axion.defaults.dimensionHeight=5;axion.refresh();")
        page.wait_for_timeout(80)
    def select(indices):
        page.evaluate('(ids)=>{axion.doc.selection=new Set(ids.map(i=>axion.doc.entities[i].id));axion.selectionChanged();}',indices)
    def close_modal():
        if page.locator('#modal').evaluate('(e)=>e.open'):page.locator('#modal-close').click()
    def submit(fields=None,checks=None):
        for name,value in (fields or {}).items():
            el=page.locator(f'#modal [name="{name}"]')
            if el.evaluate('(e)=>e.tagName')=='SELECT':el.select_option(str(value))
            else:el.fill(str(value))
        for name,value in (checks or {}).items():page.locator(f'#modal [name="{name}"]').set_checked(value)
        page.locator('#modal-submit').click()
        page.wait_for_timeout(120)
        if page.locator('#modal-error').is_visible():raise AssertionError(page.locator('#modal-error').inner_text())
    def screen(point):
        q=page.evaluate('(p)=>axion.camera.project(p)',point)
        r=page.locator('#viewport').bounding_box()
        return (r['x']+q[0],r['y']+q[1])
    def click_world(point):page.mouse.click(*screen(point));page.wait_for_timeout(70)
    def fit():action('fit')
    def count():return state('axion.doc.entities.length')

    test('standalone startup opens an empty editable drawing',lambda:(eq(count(),0),eq(errors,[])))
    def workspace(name):
        page.locator(f'[data-workspace="{name}"]').click()
        page.wait_for_timeout(30)
    def visible_tabs():
        return page.evaluate("[...document.querySelectorAll('#ribbon-tab-list [data-ribbon]')].filter(b=>!b.hidden).map(b=>b.dataset.ribbon)")
    def ribbon_tabs():
        # Every tab is available in every workspace.
        ALL=['ANNOTATE','ASSEMBLY','DRAFTING','HELP','MESH','PART','SKETCH','SOLID','SURFACE','UTILITIES']
        for name in ['MODEL','DRAWING','ASSEMBLY']:
            workspace(name)
            eq(sorted(visible_tabs()),ALL)
            assert page.locator('#ribbon button').count()>2,name
        workspace('DRAWING')
    test('every workspace shows all ribbon tabs',ribbon_tabs)
    def workspace_switch_is_read_only():
        fresh();command('L 0,0 100,0 ENTER')
        snapshot="JSON.stringify({e:axion.doc.serialize().entities,u:axion.doc.undoStack,r:axion.doc.redoStack})"
        before=state(snapshot)
        for name in ['MODEL','ASSEMBLY','DRAWING']:
            workspace(name)
            eq(state(snapshot),before)
    test('workspace switching leaves drawing content and undo history unchanged',workspace_switch_is_read_only)
    def commands_run_in_every_workspace():
        for name in ['MODEL','DRAWING','ASSEMBLY']:
            fresh();workspace(name)
            command('L 0,0 50,0 ENTER')
            eq(count(),1)
            # Legacy 2D commands do not pin the workspace: the chosen one stays.
            eq(state('axion.workspaceId'),name)
        workspace('DRAWING')
    test('typed commands execute in every workspace',commands_run_in_every_workspace)
    def typed_command_reveals_its_workspace():
        fresh();workspace('DRAWING')
        command('PARTNEW')
        eq(state('axion.workspaceId'),'MODEL')
        eq(state('!!axion.doc.part'),True)
        workspace('DRAWING')
    test('typed command from another workspace runs and reveals its workspace',typed_command_reveals_its_workspace)
    def ribbon_group_menu_and_tooltip():
        page.locator('[data-ribbon="SKETCH"]').click()
        menu=page.locator('#ribbon [data-group-menu]').first
        menu.click()
        assert page.locator('#ribbon .ribbon-group.open .ribbon-dropdown button').count()>1
        menu.click()
        button=page.locator('#ribbon .ribbon-large').first
        button.hover()
        assert page.locator('#ribbon-tooltip').is_visible()
        assert page.locator('#ribbon-tooltip .tip-command').inner_text().strip()
    test('ribbon group dropdown and command tooltip',ribbon_group_menu_and_tooltip)
    def contextual_finish_tab():
        eq(page.locator('#finish-sketch-tab').is_visible(),False)
        page.evaluate("axion.run('line')")
        page.wait_for_timeout(60)
        eq(page.locator('#finish-sketch-tab').is_visible(),True)
        page.locator('#finish-sketch-tab').click()
        assert page.locator('#ribbon [data-action="finish-tool"]').count()>=1
        page.evaluate("axion.cancel(false)")
        page.wait_for_timeout(60)
        eq(page.locator('#finish-sketch-tab').is_visible(),False)
    test('FINISH SKETCH contextual tab appears while a sketch tool is active',contextual_finish_tab)
    def browser_tree():
        page.locator('[data-explorer="model"]').click()
        tree=page.locator('#explorer-list .browser-tree').inner_text()
        for label in ['Document Settings','Named Views','Origin','Bodies','Sketches','Components','Constraints']:
            assert label in tree,label
        assert page.locator('[data-view="iso"]').count()>=1
    test('browser tree shows model sections and named views',browser_tree)
    def browser_selection_and_visibility():
        fresh();command('L 0,0 100,0 ENTER')
        row=page.locator('#explorer-list [data-browser-entity]').first
        assert row.count()==1
        row.click();eq(state('axion.doc.selection.size'),1)
        row.locator('[data-browser-action="toggle"]').click()
        eq(state('axion.doc.entities[0].hidden'),True)
        row.locator('[data-browser-action="toggle"]').click()
        eq(state('axion.doc.entities[0].hidden'),False)
    test('browser row selects geometry and eye icon toggles visibility',browser_selection_and_visibility)
    def browser_context_menu():
        fresh();command('CIRCLE 0,0 20')
        page.locator('#explorer-list [data-browser-entity]').first.click()
        page.locator('#explorer-list [data-browser-entity]').first.click(button='right')
        assert page.locator('#context-menu .menu-item').count()>=4
        assert page.locator('#marking-menu').is_hidden()
        page.locator('#context-menu [data-action="erase"]').click()
        page.wait_for_timeout(120)
        eq(state('axion.doc.entities.length'),0)
    test('browser context menu is the single Axion menu and erases real objects',browser_context_menu)
    def viewcube_navigation():
        action('view-iso');page.wait_for_timeout(90)
        page.locator('#viewcube [data-view="front"]').click()
        page.wait_for_timeout(420)
        assert abs(state('axion.camera.pitch'))<0.02
        direction=state('axion.camera.direction')
        assert abs(direction[0])<.02 and abs(direction[1]+1)<.02 and abs(direction[2])<.02
        page.locator('#viewcube .cube-corner:visible').first.click()
        page.wait_for_timeout(420)
        assert state('axion.camera.pitch')>0.4
        yaw=state('axion.camera.yaw')
        page.locator('#viewcube [data-rotate="1"]').click()
        page.wait_for_timeout(420)
        assert abs(state('axion.camera.yaw')-yaw)>1
        page.locator('#viewcube [data-action="view-home"]').click()
        assert state('axion.camera.pitch')>0.4
    test('view cube faces, corners, rotation and Home change the camera',viewcube_navigation)
    def viewcube_follows_camera():
        front='#viewcube .cube-face[data-view="front"] polygon'
        action('view-iso');page.wait_for_timeout(90)
        before=page.locator(front).get_attribute('points')
        page.locator('#view-select').select_option('front');page.wait_for_timeout(90)
        assert page.locator(front).get_attribute('points')!=before
        action('view-iso');page.wait_for_timeout(90)
        before=page.locator(front).get_attribute('points')
        box=page.locator('#viewport').bounding_box()
        x,y=box['x']+box['width']*.45,box['y']+box['height']*.55
        page.mouse.move(x,y);page.mouse.down(button='right');page.mouse.move(x+70,y+35,steps=6);page.mouse.up(button='right')
        page.wait_for_timeout(90)
        assert page.locator(front).get_attribute('points')!=before
    test('view cube geometry follows presets and mouse orbit in real time',viewcube_follows_camera)
    def viewcube_edges_corners_and_drag():
        action('view-iso');page.wait_for_timeout(90)
        for selector in ('.cube-edge','.cube-corner'):
            visible=state(f"(()=>{{const l=[...document.querySelectorAll('#viewcube {selector}')];return l.findIndex(e=>getComputedStyle(e).display!=='none');}})()")
            assert visible>=0,selector
            expected=state(f"document.querySelectorAll('#viewcube {selector}')[{visible}].dataset.dir.split(',').map(Number)")
            page.locator('#viewcube '+selector).nth(visible).click()
            page.wait_for_timeout(420)
            direction=state('axion.camera.direction')
            length=math.sqrt(sum(v*v for v in expected))
            assert sum(direction[i]*expected[i] for i in range(3))/length>.999,(selector,expected,direction)
        yaw=state('axion.camera.yaw')
        box=page.locator('#viewcube svg').bounding_box()
        cx,cy=box['x']+box['width']/2,box['y']+box['height']/2
        page.mouse.move(cx,cy);page.mouse.down();page.mouse.move(cx+35,cy+12,steps=6);page.mouse.up()
        page.wait_for_timeout(90)
        assert abs(state('axion.camera.yaw')-yaw)>.1
        assert abs(state('axion.camera.pitch'))<math.pi/2
    test('view cube edges, corners and drag orbit without snapping',viewcube_edges_corners_and_drag)
    def viewcube_projection_and_sheet():
        action('view-iso');page.wait_for_timeout(90)
        eq(state('axion.camera.perspective'),False)
        page.locator('#viewcube svg').dblclick(position={'x':5,'y':5})
        page.wait_for_timeout(90)
        eq(state('axion.camera.perspective'),True)
        page.locator('#viewcube svg').dblclick(position={'x':5,'y':5})
        page.wait_for_timeout(90)
        eq(state('axion.camera.perspective'),False)
        page.locator('[data-layout="sheet"]').click();page.wait_for_timeout(90)
        eq(page.locator('#viewcube').is_visible(),False)
        page.locator('[data-layout="model"]').click();page.wait_for_timeout(90)
        eq(page.locator('#viewcube').is_visible(),True)
    test('view cube toggles projection and hides on the drawing sheet',viewcube_projection_and_sheet)
    def navigation_panel():
        for action in ['fit','zoomin','zoomout','pan','orbit','look-at','view-home','display-settings','grid-snaps']:
            assert page.locator(f'#navigation-tools [data-action="{action}"]').count()==1,action
        before=state('axion.camera.target')
        page.locator('#navigation-tools [data-action="look-at"]').click()
        eq(state('axion.tool.id'),'look-at')
        box=page.locator('#viewport').bounding_box()
        page.mouse.click(box['x']+box['width']*0.65,box['y']+box['height']*0.4)
        assert state('axion.camera.target')!=before
    test('bottom navigation exposes look-at, display and grid controls',navigation_panel)
    def timeline_history():
        fresh();command('L 0,0 100,0 ENTER');command('C 200,0 20')
        items=page.locator('#timeline .timeline-item')
        assert items.count()>=3,items.count()
        assert page.locator('#timeline .timeline-item.start').count()==1
        items.nth(1).click();assert state('axion.doc.selection.size')>=1
        items.nth(1).dblclick();assert page.locator('#modal').evaluate('(e)=>e.open');close_modal()
        action('undo');assert page.locator('#timeline .timeline-item.undone').count()>=1
    test('timeline reflects real undo history and opens operation details',timeline_history)
    def marking_menu():
        fresh();command('L 0,0 50,0 ENTER')
        box=page.locator('#viewport').bounding_box()
        page.mouse.click(box['x']+box['width']*0.5,box['y']+box['height']*0.45,button='right')
        page.wait_for_timeout(120)
        assert page.locator('#context-menu').is_visible(),page.evaluate("({hidden:document.getElementById('context-menu').hidden,items:document.querySelectorAll('#context-menu .menu-item').length,tool:axion.tool?.id})")
        assert page.locator('#marking-menu').is_hidden()
        assert page.locator('#context-menu .menu-item').count()>=3
        page.locator('#context-menu [data-action="fit"]').click()
        assert page.locator('#context-menu').is_hidden()
    test('right click opens exactly one Axion context menu, never the radial menu',marking_menu)
    def command_panel():
        fresh();command('REC 0,0 40,30');select([0]);action('extrude')
        assert page.locator('#command-panel').is_visible()
        for field in ['cp-direction','cp-distance','cp-operation']:
            assert page.locator(f'#command-panel [name="{field}"]').count()==1
        page.locator('#command-panel [name="cp-distance"]').evaluate("(e)=>{e.value='15';e.dispatchEvent(new Event('input',{bubbles:true}))}")
        eq(page.locator('#modal [name="height"]').input_value(),'15')
        page.locator('#command-panel [data-command-panel-apply]').click();page.wait_for_timeout(120)
        eq(count(),2)
        assert not page.locator('#command-panel').is_visible()
    test('extrude parameters dock on the right and apply live values',command_panel)
    def light_dark():
        eq(state('axion.theme'),'light');eq(state('document.documentElement.dataset.theme'),'light')
        action('theme');eq(state('axion.theme'),'dark');eq(state('document.documentElement.dataset.theme'),'dark')
        action('theme');eq(state('axion.theme'),'light');eq(state('document.documentElement.dataset.theme'),'light')
    test('light default and theme toggle update the document',light_dark)
    def settings_theme():
        action('settings');assert page.locator('#modal [name="theme"]').count()==1
        page.locator('#modal [name="theme"]').select_option('dark');page.locator('#modal-submit').click();page.wait_for_timeout(90)
        eq(state('axion.theme'),'dark');eq(state('document.documentElement.dataset.theme'),'dark')
        action('settings');page.locator('#modal [name="theme"]').select_option('light');page.locator('#modal-submit').click();page.wait_for_timeout(90)
        eq(state('axion.theme'),'light');eq(state('document.documentElement.dataset.theme'),'light')
    test('settings dialog switches themes',settings_theme)
    def draw_commands():
        fresh();command('LINE 0,0 100,0 @0,80 ENTER');eq(count(),2)
        eq(state('axion.doc.entities[1].points'),[[100,0,0],[100,80,0]])
        command('REC 150,0 250,80');command('CIRCLE 200,40 20');eq(count(),4)
        eq(state('axion.doc.entities[2].closed'),True);near(state('axion.doc.entities[3].radius'),20)
        command('PLINE 0,150 60,150 @0,60 C');eq(state('axion.doc.entities.at(-1).closed'),True)
        fit()
    test('command line creates exact lines, rectangle, circle and closed polyline',draw_commands)
    def polar_line():
        fresh();command('L 0,0 @100<30 ENTER');near(state('axion.doc.entities[0].points[1][0]'),86.6025403784);near(state('axion.doc.entities[0].points[1][1]'),50)
    test('relative polar coordinate input',polar_line)
    def arc_spline():
        fresh();command('ARC 10,0 0,10 -10,0');command('ELLIPSE 40,0 50,0 5');command('SPLINE 0,20 10,40 20,10 30,20 ENTER');eq(state('axion.doc.entities.map(e=>e.type)'),['ARC','ELLIPSE','SPLINE'])
    test('arc, ellipse and spline drawing commands',arc_spline)
    def moves():
        fresh();command('L 0,0 100,0 ENTER');select([0]);command('MOVE 0,0 @25,30');eq(state('axion.doc.entities[0].points[0]'),[25,30,0]);select([0]);command('COPY 0,0 @0,50');eq(count(),2)
        command('UNDO');eq(count(),1);command('REDO');eq(count(),2)
    test('move, copy, undo and redo edit real geometry',moves)
    def rotate_scale():
        fresh();command('L 0,0 100,0 ENTER');select([0]);command('ROTATE 0,0 90');near(state('axion.doc.entities[0].points[1][1]'),100);select([0]);command('SCALE 0,0 2');near(state('axion.doc.entities[0].points[1][1]'),200)
    test('numeric rotation and scale',rotate_scale)
    def mouse_line():
        fresh();page.locator('#viewport-tools [data-action="line"]').click();click_world([0,0,0]);click_world([300,100,0]);page.keyboard.press('Escape');eq(count(),1);near(state('axion.doc.entities[0].points[1][0]'),300,2.5);near(state('axion.doc.entities[0].points[1][1]'),100,2.5)
    test('mouse drawing through toolbar',mouse_line)
    def snap_line():
        fresh();command('L 0,0 100,0 ENTER');fit();page.evaluate('axion.settings.osnap=true');page.locator('#viewport-tools [data-action="line"]').click();x,y=screen([100,0,0]);page.mouse.click(x+4,y+3);eq(state('axion.tool.points[0]'),[100,0,0]);click_world([60,20,0]);page.keyboard.press('Escape');eq(count(),2)
    test('endpoint object snap resolves imprecise mouse clicks',snap_line)
    def select_and_grip():
        fresh();command('L 0,0 100,0 ENTER');fit();click_world([30,0,0]);eq(state('axion.doc.selection.size'),1)
        start=screen([100,0,0]);end=screen([80,10,0]);page.mouse.move(*start);page.mouse.down();page.mouse.move(*end,steps=8);page.mouse.up();near(state('axion.doc.entities[0].points[1][0]'),80,.3);near(state('axion.doc.entities[0].points[1][1]'),10,.3)
        action('undo');eq(state('axion.doc.entities[0].points[1]'),[100,0,0])
    test('click selection, endpoint grip editing and undo',select_and_grip)
    def selection_window():
        fresh();command('REC 0,0 100,80');command('L 150,0 220,80 ENTER');fit();a=screen([-10,90,0]);b=screen([110,-10,0]);page.mouse.move(*a);page.mouse.down();page.mouse.move(*b,steps=8);page.mouse.up();eq(state('axion.doc.selection.size'),1);eq(state('axion.doc.selected()[0].type'),'POLYLINE')
    test('left-to-right selection window contains only enclosed objects',selection_window)
    def crossing_window():
        page.keyboard.press('Escape');a=screen([185,45,0]);b=screen([170,20,0]);page.mouse.move(*a);page.mouse.down();page.mouse.move(*b,steps=8);page.mouse.up();eq(state('axion.doc.selection.size'),1);eq(state('axion.doc.selected()[0].type'),'LINE')
    test('right-to-left crossing window selects intersecting objects',crossing_window)
    def zoom_pan():
        fresh();command('REC 0,0 100,100');fit();zoom=state('axion.camera.zoom');page.mouse.move(*screen([50,50,0]));page.mouse.wheel(0,-200);page.wait_for_timeout(100);assert state('axion.camera.zoom')>zoom
        before=state('axion.camera.target');x,y=screen([50,50,0]);page.mouse.move(x,y);page.mouse.down(button='middle');page.mouse.move(x+40,y+30,steps=5);page.mouse.up(button='middle');assert state('axion.camera.target')!=before
    test('wheel zoom and middle-button pan',zoom_pan)
    def properties():
        fresh();command('C 0,0 20');select([0]);el=page.locator('#inspector [data-prop="radius"]');el.fill('35');el.press('Tab');near(state('axion.doc.entities[0].radius'),35);action('undo');near(state('axion.doc.entities[0].radius'),20)
    test('property inspector radius change is undoable',properties)
    def layers():
        fresh();command('L 0,0 100,0 ENTER');page.locator('[data-explorer="layers"]').click();layer=state('axion.doc.entities[0].layer');row=page.locator(f'[data-layer="{layer}"]');row.locator('[data-layer-toggle="visible"]').click();eq(state('axion.doc.visible(axion.doc.entities[0])'),False);row.locator('[data-layer-toggle="visible"]').click();row.locator('[data-layer-toggle="locked"]').click();action('selectall');eq(state('axion.doc.selection.size'),0);row.locator('[data-layer-toggle="locked"]').click();action('selectall');eq(state('axion.doc.selection.size'),1)
    test('layer visibility and lock controls affect selection and editing',layers)
    def newlayer():
        action('new-layer');submit({'name':'TEST LAYER'});assert state("axion.doc.layers.some(l=>l.name==='TEST LAYER')")
    test('new layer dialog creates a real layer',newlayer)
    def hatch():
        fresh();command('REC 0,0 100,100');select([0]);action('hatch');submit({'pattern':'cross','spacing':8});eq(count(),2);eq(state('axion.doc.entities[1].type'),'HATCH');assert state('axion.doc.geometry(axion.doc.entities[1]).segments.length')>10
    test('hatching selected boundaries creates clipped geometry',hatch)
    def dimensions_text():
        fresh();command('DIM 0,0 100,0 -15');eq(state('axion.doc.entities[0].type'),'DIMENSION');near(state('axion.doc.entities[0].offset'),-15)
        action('text');submit({'text':'Editable annotation','height':8,'rotation':15});command('20,30');eq(state('axion.doc.entities[1].text'),'Editable annotation')
    test('dimension and text dialogs create editable annotations',dimensions_text)
    def dimension_text_grip():
        fresh();command('DIM 0,0 100,0 15');fit();select([0])
        eq(state("axion.gripAt(axion.camera.project(axion.doc.geometry(axion.doc.entities[0]).texts[0].position))?.kind"),'dim-text')
        before=state('axion.doc.geometry(axion.doc.entities[0]).texts[0].position')
        start=screen(before);end=screen([before[0]+20,before[1]+30,0])
        page.mouse.move(*start);page.mouse.down();page.mouse.move(*end,steps=8);page.mouse.up();page.wait_for_timeout(80)
        after=state('axion.doc.geometry(axion.doc.entities[0]).texts[0].position')
        near(after[0],before[0]+20,1);near(after[1],before[1]+30,1)
    test('dragging a linear dimension text moves only its label',dimension_text_grip)
    def dimension_arrow_flip():
        fresh();command('DIM 0,0 100,0 15');fit();select([0])
        tris='axion.doc.geometry(axion.doc.entities[0]).triangles'
        apex=state(tris+'[0].points[0]');inside=state(tris+'[0].points[1][0]')
        eq(page.evaluate('(p)=>axion.gripAt(axion.camera.project(p))?.kind',apex),'dim-arrow')
        click_world(apex);eq(state('axion.doc.entities[0].arrowOutside'),True)
        outside=state(tris+'[0].points[1][0]');assert outside<apex[0]<inside
        extent=state('Math.min(...axion.doc.geometry(axion.doc.entities[0]).segments.flat().map(p=>p[0]))')
        assert extent<outside-1
        second=state(tris+'[1].points[1][0]');assert second>100
        click_world(apex);eq(state('axion.doc.entities[0].arrowOutside'),False)
        eq(state(tris+'[0].points[1][0]'),inside)
    test('clicking a dimension arrow grip flips both arrowheads',dimension_arrow_flip)
    def arrays():
        fresh();command('C 0,0 10');select([0]);action('array');submit({'columns':3,'rows':2,'dx':30,'dy':40});eq(count(),6);eq(len(set(state('axion.doc.entities.map(e=>e.id)'))),6);action('undo');eq(count(),1)
    test('rectangular array uses unique editable objects and one undo',arrays)
    def polar_array():
        fresh();command('C 20,0 4');select([0]);action('array');submit({'kind':'polar','count':4,'angle':360,'cx':0,'cy':0});eq(count(),4);near(state('axion.doc.entities[1].center[1]'),20)
    test('polar array rotates geometry about the specified center',polar_array)
    def trim():
        fresh();command('L 0,0 100,0 ENTER');command('L 25,-30 25,30 ENTER');command('L 75,-30 75,30 ENTER');fit();action('trim');click_world([50,0,0]);page.keyboard.press('Escape');eq(count(),4);lengths=state("axion.doc.entities.filter(e=>Math.abs(e.points[0][1])<1e-8&&Math.abs(e.points[1][1])<1e-8).map(e=>Axion.Math.V.dist(...e.points))");eq(len(lengths),2);near(sum(lengths),50)
    test('trim removes a bounded interval and preserves both line remainders',trim)
    def trim_spline_imported_knots():
        fresh()
        # DXF/imported splines keep their original knot domain (here 0..10),
        # while tessellation sample indices are normalized — the cut must be
        # converted back to the knot domain before splitting.
        page.evaluate("""()=>{
          axion.doc.add({type:'SPLINE',controlPoints:[[0,0,0],[25,40,0],[50,-40,0],[75,40,0],[100,0,0]],
            degree:3,knots:Axion.Geo.uniformKnots(5,3).map(k=>k*10)});
          axion.doc.add({type:'LINE',points:[[34,-100,0],[34,100,0]]});
          axion.doc.add({type:'LINE',points:[[66,-100,0],[66,100,0]]});
          axion.refresh();}""")
        fit();action('trim')
        mid=state('Axion.Geo.nurbs(axion.doc.entities[0],0.5)')
        click_world(mid);page.keyboard.press('Escape')
        eq(count(),4)
        parts=state("axion.doc.entities.filter(e=>e.type==='SPLINE').map(e=>({n:e.controlPoints.length,lo:e.knots[0],hi:e.knots[e.knots.length-1]}))")
        eq(len(parts),2)
        for part in parts:
            assert part['n']>=2 and part['lo']>=-1e-9 and part['hi']<=10+1e-9,part
    test('trim splits an imported spline with a non-unit knot domain',trim_spline_imported_knots)
    def extend():
        fresh();command('L 0,0 50,0 ENTER');command('L 100,-20 100,20 ENTER');fit();action('extend');click_world([48,0,0]);page.keyboard.press('Escape');near(state('axion.doc.entities[0].points[1][0]'),100)
    test('extend reaches an intersecting line boundary',extend)
    def join_explode():
        fresh();command('L 0,0 100,0 100,50 ENTER');select([0,1]);action('join');eq(count(),1);eq(state('axion.doc.entities[0].type'),'POLYLINE');select([0]);action('explode');eq(count(),2)
    test('join and explode preserve connected geometry',join_explode)
    def solid():
        fresh();action('box');submit({'x':0,'y':0,'z':0,'width':10,'depth':20,'height':30});eq(count(),1);near(state('Axion.Geo.volume(axion.doc.entities[0])'),6000);eq(state('axion.workspace'),'3d');eq(state('axion.renderer.style'),'shaded-edges')
    test('box dialog creates a measurable 3D mesh',solid)
    def styles_views():
        fresh();action('box');submit({'x':0,'y':0,'z':0,'width':10,'depth':20,'height':30})
        for style in ['wireframe','shaded','shaded-edges','xray']:
            page.locator('#style-select').select_option(style);page.wait_for_timeout(80)
            eq(state('axion.renderer.style'),style)
            assert state('axion.renderer.stats.entities')>0,style+' rendered no geometry'
        for view in ['top','front','right','iso']:
            page.locator('#view-select').select_option(view)
            assert state('axion.camera.matrix.every(Number.isFinite)')
        action('perspective');eq(state('axion.camera.perspective'),True);action('perspective')
    test('3D view and visual-style controls change the renderer',styles_views)
    def extrusion():
        fresh();command('REC 0,0 40,30');select([0]);action('extrude');submit({'height':20},{'keep':False});eq(count(),1);near(state('Axion.Geo.volume(axion.doc.entities[0])'),24000)
    test('extrude creates a closed mesh and optionally removes its source',extrusion)
    def boolean_subtract():
        fresh();page.evaluate("axion.doc.transaction('test fixtures',()=>{axion.doc.add(Axion.Geo.box([0,0,0],10,10,10));axion.doc.add(Axion.Geo.box([5,0,0],10,10,10));});");select([0,1]);action('subtract');eq(count(),1);near(state('Axion.Geo.volume(axion.doc.entities[0])'),500);action('undo');eq(count(),2)
    test('Boolean subtract and undo operate on actual mesh geometry',boolean_subtract)
    def section():
        select([0]);action('section');submit({'z':5});assert state("axion.doc.entities.some(e=>e.type==='LINE'&&Math.abs(e.points[0][2]-5)<1e-8)")
    test('section creates line geometry on a specified Z plane',section)
    def transform3d():
        select([0]);old=state('axion.doc.entities[0].vertices[0]');action('transform3d');submit({'x':10,'y':20,'z':30,'rx':0,'ry':0,'rz':0,'scale':1});new=state('axion.doc.entities[0].vertices[0]');eq(new,[old[0]+10,old[1]+20,old[2]+30])
    test('3D transform dialog translates mesh vertices',transform3d)
    def palette():
        page.locator('#viewport').focus();page.keyboard.press('Control+k');eq(page.locator('#command-palette').evaluate('(e)=>e.open'),True);page.locator('#palette-search').fill('diagnostics');assert page.locator('.palette-item').count()>=1;page.locator('#palette-search').press('Enter');eq(page.locator('#modal-title').inner_text(),'Renderer diagnostics');close_modal()
    test('command palette search and keyboard execution',palette)
    def mirror():
        fresh();command('L 20,10 40,30 ENTER');select([0]);command('MIRROR 0,0 0,100');eq(count(),2);near(state('axion.doc.entities[0].points[0][0]'),20);near(state('axion.doc.entities[0].points[0][1]'),10);near(state('axion.doc.entities[1].points[0][0]'),-20);near(state('axion.doc.entities[1].points[0][1]'),10)
    test('mirror copies the geometry and keeps the originals in place',mirror)
    def offset():
        fresh();command('C 0,0 20');select([0]);fit();action('offset');submit({'distance':5});click_world([30,0,0]);page.keyboard.press('Escape');eq(count(),2);near(state('axion.doc.entities[1].radius'),25)
    test('offset circle through modal and mouse-side selection',offset)
    def fillet():
        fresh();command('L 0,0 100,0 ENTER');command('L 0,0 0,100 ENTER');select([0,1]);action('fillet');submit({'distance':10});eq(count(),3);near(state('axion.doc.entities[2].radius'),10);eq(state('axion.doc.entities[2].type'),'ARC');action('undo');eq(count(),2)
    test('fillet trims two lines and creates a real tangent arc',fillet)
    def chamfer():
        select([0,1]);action('chamfer');submit({'distance':12});eq(count(),3);near(state('Axion.Math.V.dist(...axion.doc.entities[2].points)'),12*2**.5)
    test('chamfer creates the expected diagonal setback',chamfer)
    def revolve():
        fresh();command('REC 10,0 20,30');select([0]);action('revolve');submit({'axis':'y','angle':360,'segments':32},{'keep':False});eq(count(),1);eq(state('axion.doc.entities[0].type'),'MESH');near(state('Axion.Geo.volume(axion.doc.entities[0])'),32/2*__import__('math').sin(2*__import__('math').pi/32)*(400-100)*30,.01)
    test('revolve produces the expected tessellated ring volume',revolve)
    def text_rotation():
        fresh();action('text');submit({'text':'Rotated text','height':10});command('0,0');select([0]);command('ROTATE 0,0 30');select([0]);assert state('!!axion.doc.entities[0].direction');el=page.locator('#inspector [data-prop="rotationDeg"]');el.fill('90');el.press('Tab');near(state('Axion.Geo.textAxes(axion.doc.entities[0]).x[1]'),1);assert not state('!!axion.doc.entities[0].direction')
        page.evaluate('axion.textDialog(axion.doc.entities[0])');submit({'rotation':180});near(state('Axion.Geo.textAxes(axion.doc.entities[0]).x[0]'),-1)
    test('inspector and text dialog override transformed text direction correctly',text_rotation)
    def grouping():
        fresh();command('L 0,0 100,0 ENTER');command('L 0,40 100,40 ENTER');eq(count(),2);select([0,1]);action('group');eq(count(),1);eq(state('axion.doc.entities[0].type'),'INSERT');select([0]);action('ungroup');eq(count(),2)
    test('group and ungroup update entity organization',grouping)
    def clipboard():
        fresh();command('REC 0,0 100,50');select([0]);page.locator('#viewport').focus();page.keyboard.press('Control+c');eq(state('axion.clipboard.length'),1);page.keyboard.press('Control+v');command('200,0');eq(count(),2);near(state('axion.doc.entities[1].points[0][0]'),200);eq(len(set(state('axion.doc.entities.map(e=>e.id)'))),2)
    test('keyboard in-app copy and paste creates independent geometry',clipboard)
    def units():
        fresh();command('L 0,0 254,0 ENTER');action('units');submit({'units':'in'},{'convert':True});eq(state('axion.doc.units'),'in');near(state('axion.doc.entities[0].points[1][0]'),10);action('undo');eq(state('axion.doc.units'),'mm');near(state('axion.doc.entities[0].points[1][0]'),254)
    test('units conversion rescales actual geometry and is undoable',units)
    def ribbon_layer():
        fresh();page.evaluate("axion.setRibbon('SKETCH')");command('L 0,0 100,0 ENTER');page.evaluate("axion.doc.selection=new Set([axion.doc.entities[0].id]);axion.refresh()")
        def pick(name):page.evaluate(f"const s=document.getElementById('ribbon-layer');s.value=[...s.options].find(o=>o.textContent==='{name}').value;s.dispatchEvent(new Event('change',{{bubbles:true}}))")
        pick('A-OPENING')
        eq(state('axion.doc.layerMap.get(axion.doc.entities[0].layer).name'),'A-OPENING');eq(count(),1)
        page.evaluate("axion.doc.selection.clear();axion.refresh()");pick('A-WALL')
        eq(state('axion.doc.layerMap.get(axion.doc.currentLayer).name'),'A-WALL');eq(state('axion.doc.layerMap.get(axion.doc.entities[0].layer).name'),'A-OPENING')
        page.evaluate("axion.doc.selection=new Set([axion.doc.entities[0].id]);axion.refresh()");pick('A-CENTER')
        eq(state('axion.doc.layerMap.get(axion.doc.entities[0].layer).name'),'A-CENTER');action('undo');eq(state('axion.doc.layerMap.get(axion.doc.entities[0].layer).name'),'A-OPENING')
    test('ribbon layer select reassigns active selection or changes the current layer',ribbon_layer)
    def toggles():
        fresh();page.locator('#viewport').focus()
        for key,setting in [('F3','osnap'),('F7','grid'),('F8','ortho'),('F9','snap'),('F10','polar')]:
            old=state('axion.settings.'+setting);page.keyboard.press(key);eq(state('axion.settings.'+setting),not old)
        page.evaluate('axion.settings.grid=true;axion.settings.ortho=false;axion.settings.snap=false;axion.settings.polar=false;axion.refresh()')
    test('function-key drafting toggles change real editor settings',toggles)
    def pick_front_face():
        fresh();page.evaluate("axion.doc.transaction('test occlusion',()=>{axion.doc.add(Axion.Geo.box([-50,-50,0],100,100,10));axion.doc.add(Axion.Geo.box([-50,-50,30],100,100,10));});axion.setStyle('shaded');axion.setView('top');axion.fit();")
        click_world([5,3,40]);eq(state('axion.doc.selected()[0].id'),state('axion.doc.entities[1].id'))
    test('shaded face picking selects the nearest overlapping mesh',pick_front_face)
    def dxf_worker():
        page.locator('#file-input').set_input_files(str(ROOT/'tests/fixtures/external.dxf'));page.wait_for_function("axion.doc.name==='external'",timeout=20000);assert count()>25;assert state("axion.doc.entities.some(e=>e.text==='±BOLT · Żółć Ω 😀')");assert state('!!axion.worker');eq(state('axion.lastImportReport.skipped'),{});close_modal()
    test('file input imports independent DXF through the worker',dxf_worker)
    def native_file():
        page.locator('#file-input').set_input_files(str(ROOT/'examples/courtyard.kcad'));page.wait_for_function("axion.doc.name.includes('Courtyard')",timeout=10000);eq(count(),265)
    test('native project file input restores the complete drawing',native_file)
    def dwg_mislabeled_dxf():
        import shutil
        import subprocess
        if not os.environ.get('AXION_TEST_URL'):
            return 'skipped (DWG codec bridge requires the local server, not standalone HTML)'
        exe = shutil.which('dxf2dwg')
        if not exe:
            return 'skipped (no dxf2dwg converter on PATH)'
        subprocess.run([exe, '-v0', '-y', '-o', str(OUT/'mislabeled.dxf'), str(ROOT/'tests/fixtures/analytic-roundtrip.dxf')], check=True, capture_output=True, timeout=60)
        assert (OUT/'mislabeled.dxf').read_bytes().startswith(b'AC10'), 'converter did not produce DWG data'
        page.locator('#file-input').set_input_files(str(OUT/'mislabeled.dxf'))
        page.wait_for_function("axion.doc.name==='mislabeled'", timeout=20000)
        assert count()>0
        assert state('axion.lastImportReport.warnings.some(w=>w.includes("DWG data"))')
        close_modal()
    test('a DWG saved with a .dxf extension opens through the codec bridge',dwg_mislabeled_dxf)
    def dxf_export():
        with page.expect_download(timeout=15000) as d:
            page.evaluate("axion.run('export-dxf')")
        download=d.value;assert download.suggested_filename.endswith('.dxf');download.save_as(OUT/'browser-export.dxf');assert (OUT/'browser-export.dxf').stat().st_size>10000
    test('DXF export produces an actual browser download',dxf_export)
    def native_export():
        # The active document at this point is the one opened by the previous
        # test (the codec-bridge mislabeled DWG, when a converter is on PATH),
        # so compare against the live document instead of a hard-coded count.
        expected=state('axion.doc.entities.length')
        with page.expect_download(timeout=15000) as d:page.locator('#quick-access [data-action="save"]').click()
        download=d.value;assert download.suggested_filename.endswith('.axdrw'),download.suggested_filename
        download.save_as(OUT/'browser-export.axdrw')
        with zipfile.ZipFile(OUT/'browser-export.axdrw') as archive:
            manifest=json.loads(archive.read('manifest.json'))
            document=json.loads(archive.read('document.json'))
        eq(manifest['format'],'axion');eq(manifest['type'],'drawing')
        eq(len(document['data']['legacy']['entities']),expected)
    test('Save project produces a valid native browser download',native_export)
    def legacy_export():
        expected=state('axion.doc.entities.length')
        with page.expect_download(timeout=15000) as d:page.evaluate("axion.run('save-legacy')")
        download=d.value;assert download.suggested_filename.endswith('.kcad'),download.suggested_filename
        download.save_as(OUT/'browser-export.kcad')
        data=json.loads((OUT/'browser-export.kcad').read_text(encoding='utf-8'))
        eq(data['format'],'kestrel-cad');eq(len(data['entities']),expected)
    test('Legacy .kcad export remains available on demand',legacy_export)
    def png_export():
        with page.expect_download(timeout=15000) as d:page.evaluate("axion.run('export-png')")
        d.value.save_as(OUT/'browser-export.png');eq((OUT/'browser-export.png').read_bytes()[:8],b'\x89PNG\r\n\x1a\n');assert (OUT/'browser-export.png').stat().st_size>30000
    test('PNG export captures the actual viewport',png_export)
    def svg_export():
        action('export-svg')
        with page.expect_download(timeout=15000) as d:submit()
        d.value.save_as(OUT/'browser-export.svg');text=(OUT/'browser-export.svg').read_text(encoding='utf-8');assert text.startswith('<svg');assert '<path' in text
    test('SVG export produces vector geometry',svg_export)
    def dwg_unavailable():
        action('dwg-setup');assert page.locator('#modal').evaluate('(e)=>e.open');assert 'DWG' in page.locator('#modal-title').inner_text();assert 'codec' in page.locator('#modal-body').inner_text().lower();close_modal()
    test('DWG dialog reports the optional codec requirement',dwg_unavailable)
    def primitive_inventory():
        for kind in ['cylinder','sphere','cone','torus']:
            fresh();action(kind);submit({'radius':10,**({'minor':2} if kind=='torus' else {}),**({'height':20} if kind in ['cylinder','cone'] else {})});eq(count(),1);assert state('Axion.Geo.volume(axion.doc.entities[0])')>0
    test('cylinder, sphere, cone and torus tools create positive-volume meshes',primitive_inventory)
    def help_and_screens():
        action('help');assert 'DWG' in page.locator('#modal-body').inner_text();close_modal();command('LINE 0,0 100,0 100,100 0,100 C ENTER');page.wait_for_timeout(300);page.mouse.move(10,10)
        page.evaluate("axion.theme='dark';axion.applyTheme()");page.wait_for_timeout(80);page.screenshot(path=str(OUT/'axion-2d-dark.png'),full_page=True)
        page.evaluate("axion.theme='light';axion.applyTheme()");page.wait_for_timeout(80);page.screenshot(path=str(OUT/'axion-2d-light.png'),full_page=True)
        page.evaluate("axion.theme='dark';axion.applyTheme()");page.evaluate("axion.doc.add(Axion.Geo.box([0,0,0],40,30,20));axion.setWorkspace('3d');axion.fit(false);axion.refresh()");page.wait_for_timeout(350);page.mouse.move(10,10);page.screenshot(path=str(OUT/'axion-3d-dark.png'),full_page=True)
    test('help dialog and 2D/3D screens',help_and_screens)
    def part_default_selection_filter():
        # TASK-3: the filter default follows the document type. The app starts
        # as a 2D drawing (body filter); creating a Part must switch to face
        # filter, otherwise a click selects only the whole body.
        fresh()
        eq(state('axion.selectionKind'),'body')
        action('new-part')
        eq(state('axion.doc.type'),'part')
        eq(state('axion.selectionKind'),'face')
        checked=page.evaluate("[...document.querySelectorAll('#selection-filters input[name=selection-filter]')].filter(x=>x.checked).map(x=>x.value)")
        eq(checked,['face'])
        action('new')
        eq(state('axion.selectionKind'),'body')
    test('new Part starts in face filter; new 2D drawing returns to body filter',part_default_selection_filter)
    diagnostics=state('axion.diagnosticData()')
    report={'suite':'Chromium browser integration','loading':'localhost/server' if url else 'offline set_content; insecure context; Canvas compatibility renderer','passed':sum(r['status']=='passed' for r in results),'failed':sum(r['status']=='failed' for r in results),'javascript_errors':errors,'diagnostics':diagnostics,'tests':results}
    (OUT/'browser-results.json').write_text(json.dumps(report,indent=2))
    print('\nRESULT',report['passed'],'passed;',report['failed'],'failed; JavaScript errors:',errors,flush=True)
    browser.close()
    sys.exit(report['failed']>0 or bool(errors))
