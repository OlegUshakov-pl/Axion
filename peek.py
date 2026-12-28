import io
p = 'D:\\ai_projects\\Axion\\web\\src\\commands-base.js'
s = io.open(p, encoding='utf-8', newline='').read()
# Show what follows the command-history block
j = s.find("case 'command-history'")
print(repr(s[j:j+420]))
