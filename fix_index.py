import io
import re
p = 'D:\\ai_projects\\Axion\\web\\index.html'
s = io.open(p, encoding='utf-8', newline='').read()
start = s.index(' <section id="command-dock"')
end = s.index('</section>', start) + len('</section>')
s = s[:start] + s[end:]
# Remove the leading newline that precedes <footer
s = re.sub(r'\n{3,}', '\n\n', s)
io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('Removed command-dock section')
