import io
p = 'D:\\ai_projects\\Axion\\web\\src\\app.js'
s = io.open(p, encoding='utf-8', newline='').read()

# 1. Remove commandLineVisible from constructor (line 59)
old1 = "this.commandLineVisible = false;"
s = s.replace(old1, "")

# 2. Remove applyCommandLine method (lines 953-960)
old2 = """        /* Command line is an optional power-user panel; hidden by default. */
        applyCommandLine() {
            const dock = $('command-dock');
            if (!dock) return;
            dock.hidden = !this.commandLineVisible;
            document.documentElement.classList.toggle('hide-command-line', !this.commandLineVisible);
            const toggle = document.querySelector('[data-action="toggle-command-line"]');
            if (toggle) toggle.setAttribute('aria-pressed', String(!!this.commandLineVisible));
        }
        setCommandLineVisible(visible) {
            this.commandLineVisible = !!visible;
            this.applyCommandLine();
            this.savePreferences();
            this.log('Command line', this.commandLineVisible ? 'Shown.' : 'Hidden.');
        }
        /* Timeline: separate movable vertical panel; layout persisted. */"""
s = s.replace(old2, "/* Timeline: separate movable vertical panel; layout persisted. */")

# 3. Remove commandLineVisible from savePreferences (line 949)
old3 = "commandLineVisible: this.commandLineVisible,"
s = s.replace(old3, "")

# 4. Remove command-input event listeners from bind() (lines 359-364)
old4 = """            const cmd = $('command-input');
            cmd.addEventListener('input', () => this.commandSuggest());
            cmd.addEventListener('keydown', e => this.commandKey(e));
            cmd.addEventListener('focus', () => this.commandSuggest());
            cmd.addEventListener('blur', () => setTimeout(() => { $('command-suggestions').hidden = true; }, 150));"""
s = s.replace(old4, "")

# 5. Remove command-resizer isCommand part from bind() (lines 428-430)
old5 = """            for (const el of document.querySelectorAll('.panel-resizer,#command-resizer')) {
                el.addEventListener('pointerdown', e => { e.preventDefault(); const isCommand = el.id === 'command-resizer', isTimeline = el.classList.contains('timeline-resizer'), isLeft = el.classList.contains('left-resizer'), x = e.clientX, y = e.clientY, initial = isCommand ? $('command-dock').offsetHeight : isTimeline ? (this.timelineLayout?.width || 240) : isLeft ? $('explorer').offsetWidth : $('properties').offsetWidth; el.setPointerCapture(e.pointerId); const move = ev => { if (isTimeline) { const vertical = this.timelineLayout?.dock === 'bottom'; const v = clamp(initial + (vertical ? (ev.clientY - y) : (ev.clientX - x)) * (this.timelineLayout?.dock === 'left' ? -1 : 1), 160, 600); if (vertical) { document.documentElement.style.setProperty('--timeline-height', v + 'px'); this.timelineLayout = { ...this.timelineLayout, height: v }; } else { document.documentElement.style.setProperty('--timeline-width', v + 'px'); this.timelineLayout = { ...this.timelineLayout, width: v }; } } else { const v = isCommand ? clamp(initial + y - ev.clientY, 60, window.innerHeight * .4) : clamp(initial + (isLeft ? 1 : -1) * (ev.clientX - x), 170, 390); document.documentElement.style.setProperty(isCommand ? '--command-height' : isLeft ? '--left-width' : '--right-width', v + 'px'); } }; const up = () => { el.removeEventListener('pointermove', move); el.removeEventListener('pointerup', up); if (isTimeline) this.savePreferences(); }; el.addEventListener('pointermove', move); el.addEventListener('pointerup', up); });"""
s = s.replace(old5, """            for (const el of document.querySelectorAll('.panel-resizer')) {
                el.addEventListener('pointerdown', e => { e.preventDefault(); const isTimeline = el.classList.contains('timeline-resizer'), isLeft = el.classList.contains('left-resizer'), x = e.clientX, y = e.clientY, initial = isTimeline ? (this.timelineLayout?.width || 240) : isLeft ? $('explorer').offsetWidth : $('properties').offsetWidth; el.setPointerCapture(e.pointerId); const move = ev => { if (isTimeline) { const vertical = this.timelineLayout?.dock === 'bottom'; const v = clamp(initial + (vertical ? (ev.clientY - y) : (ev.clientX - x)) * (this.timelineLayout?.dock === 'left' ? -1 : 1), 160, 600); if (vertical) { document.documentElement.style.setProperty('--timeline-height', v + 'px'); this.timelineLayout = { ...this.timelineLayout, height: v }; } else { document.documentElement.style.setProperty('--timeline-width', v + 'px'); this.timelineLayout = { ...this.timelineLayout, width: v }; } } else { const v = clamp(initial + (isLeft ? 1 : -1) * (ev.clientX - x), 170, 390); document.documentElement.style.setProperty(isLeft ? '--left-width' : '--right-width', v + 'px'); } }; const up = () => { el.removeEventListener('pointermove', move); el.removeEventListener('pointerup', up); if (isTimeline) this.savePreferences(); }; el.addEventListener('pointermove', move); el.addEventListener('pointerup', up); });""")

# 6. Remove command references from updateToolPrompt (lines ~1567)
# Find and remove the command-prefix and command-input references
old6_start = "            this.log(this.tool.id.toUpperCASE(), 'Cancelled.'); this.tool = null; this.navMode = null; this.snapTarget = null; this.measureResult = null; this.previewEntities = []; $('dynamic-input').hidden = true; $('tool-banner').hidden = true; $('command-input').value = ''; $('command-suggestions').hidden = true;"
# Actually let me read the exact text first

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('Part 1 done')
