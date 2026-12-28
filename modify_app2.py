import io
p = 'D:\\ai_projects\\Axion\\web\\src\\app.js'
s = io.open(p, encoding='utf-8', newline='').read()
old = """        } if (event.key.length === 1 && !event.altKey) {
            if (!this.commandLineVisible) { this.commandLineVisible = true; this.applyCommandLine(); }
            \$('command-input').focus();
            \$('command-input').value = event.key;
            event.preventDefault();
            event.stopPropagation();
            return;
        } if (event.key === 'Escape') {"""
new = """        } if (event.key.length === 1 && !event.altKey) {
            event.preventDefault();
            event.stopPropagation();
            this.run('command-palette').catch(error => this.fail(error));
            return;
        } if (event.key === 'Escape') {"""
s = s.replace(old, new)
io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('Updated Ctrl+K handler')
