from pathlib import Path
p = Path('dany/src/main.rs')
s = p.read_text()

# Only replace inside the report() method block (between "fn report(" and the next "fn " after it)
start = s.index('    fn report(&self,out:Option<&Path>)->Result<PathBuf>{')
# find end of method: next "\n    fn " after start
end = s.index('\n    fn ', start + 10)
block = s[start:end]
new_block = block.replace('redact(', 'sanitize_text(')
n = block.count('redact(')
assert n > 0, 'no redact( in report block'
s = s[:start] + new_block + s[end:]
p.write_text(s)
print(f'replaced {n} redact() calls with sanitize_text() inside report()')
