import io, re
p = 'D:\\ai_projects\\Axion\\web\\src\\app.js'
s = io.open(p, encoding='utf-8').read()
patterns = ['command-input', 'command-suggestions', 'command-prefix', 'command-history', 'command-dock', 'commandLineVisible', 'applyCommandLine', 'setCommandLineVisible']
for pat in patterns:
    for m in re.finditer(re.escape(pat), s):
        i = m.start()
        ctx = s[max(0,i-50):i+80]
        print(f'{i}: {pat} -> {repr(ctx)}')
        print()
