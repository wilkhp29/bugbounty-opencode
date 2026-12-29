from pathlib import Path
p = Path('dany/src/main.rs')
s = p.read_text()

old = '            Self::Other => Severity::Low,'
new = '            Self::Race => Severity::High,\n            Self::Other => Severity::Low,'
assert old in s, 'severity Self::Other arm not found'
s = s.replace(old, new, 1)

p.write_text(s)
print('patched severity(): Race => High')
