from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path('D:/ai_projects/Axion')
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, args=['--no-sandbox'])
    page = browser.new_page(viewport={'width': 1600, 'height': 1000})
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto((ROOT / 'Axion.html').as_uri(), wait_until='domcontentloaded')
    page.wait_for_function('document.documentElement.dataset.ready === "true"')
    page.wait_for_timeout(1000)
    print('ready')
    # create two entities and select them
    page.evaluate("""() => { const d=axion.doc; d.transaction('Fixture',()=>{
        d.add('LINE',{points:[[0,0,0],[20,0,0]]});
        d.add('CIRCLE',{center:[40,0,0],radius:5});
        d.selection=new Set([d.entities[0].id, d.entities[1].id]);
    }); axion.selectionChanged(); }""")
    print('entities:', page.evaluate('axion.doc.entities.length'))
    print('selection:', page.evaluate('[...axion.doc.selection].length'))
    # start sketch tool (line)
    page.evaluate('axion.run("line")')
    page.wait_for_timeout(300)
    print('tool active:', page.evaluate('axion.tool ? axion.tool.id : null'))
    # try Ctrl+Z
    page.keyboard.press('Control+z')
    page.wait_for_timeout(500)
    print('after ctrl+z tool:', page.evaluate('axion.tool ? axion.tool.id : null'))
    print('after ctrl+z entities:', page.evaluate('axion.doc.entities.length'))
    print('after ctrl+z undoStack:', page.evaluate('axion.doc.undoStack.length'))
    # try group
    r = page.evaluate('(async () => { try { await axion.run("group"); return "ok"; } catch(e) { return "err: " + e.message; } })()')
    print('group result:', r)
    print('entities after group:', page.evaluate('axion.doc.entities.map(e=>e.group||null)'))
    print('errors:', errors)
    browser.close()
