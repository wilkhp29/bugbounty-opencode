from pathlib import Path
p = Path('dany/src/main.rs')
s = p.read_text()

old = 'format!("control POST without body (N/A)",path),'
new = 'format!("control POST without body for {}",path),'
n = s.count(old)
assert n >= 2, f'expected at least 2 occurrences, got {n}'
s = s.replace(old, new)

p.write_text(s)
print(f'fixed {n} format!("...",path) occurrences without specifier')
