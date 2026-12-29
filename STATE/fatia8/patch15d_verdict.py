from pathlib import Path
p = Path('STATE/fatia8/test_fatty15d.py')
s = p.read_text()
old = '    if ch["sev"] != "Critical":'
new = '    if ch["sev"].lower() != "critical":'
assert old in s, 'verdict comparison not found'
s = s.replace(old, new, 1)
p.write_text(s)
print('verdict comparison fixed (case-insensitive)')
