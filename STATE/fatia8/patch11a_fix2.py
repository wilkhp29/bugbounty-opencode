from pathlib import Path
p = Path('dany/src/main.rs')
s = p.read_text()

old = '            md.push_str(&format!("### Chain {}. {}\\n\\n", i+1, sanitize_text(&ch.name)));'
new = '            md.push_str(&format!("### Chain {}. {}\\n\\n", i+1, &ch.name));'
assert old in s, 'chain name line not found'
s = s.replace(old, new, 1)
p.write_text(s)
print('chain name no longer passed through sanitize_text (UUID survives)')
