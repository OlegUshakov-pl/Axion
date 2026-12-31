p = 'D:\\ai_projects\\Axion\\web\\src\\commands-base.js'
with open(p, encoding='utf-8', newline='') as f:
    s = f.read()

# Remove toggle-command-line case block
old1 = "case 'toggle-command-line':\r\n                    this.setCommandLineVisible(!this.commandLineVisible);\r\n                    break;\r\n"
s = s.replace(old1, '')

# Remove command-history case block
old2 = "case 'command-history': {\r\n                    if (!this.commandLineVisible) this.setCommandLineVisible(true);\r\n                    const h = $('command-dock').offsetHeight;\r\n                    document.documentElement.style.setProperty('--command-height', h > 150 ? '103px' : '240px');\r\n                    break;\r\n                }\r\n"
s = s.replace(old2, '')

with open(p, 'w', encoding='utf-8', newline='') as f:
    f.write(s)
print('Removed command-line blocks')
