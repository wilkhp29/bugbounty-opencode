from pathlib import Path
p = Path('dany/src/main.rs')
s = p.read_text()

old = '        std::env::remove_var("DANY_RACE_BODY");'
new = '        unsafe { std::env::remove_var("DANY_RACE_BODY"); }'
assert old in s, 'remove_var line not found'
s = s.replace(old, new, 1)

# Also guard if the test reads DANY_RACE_BODY anywhere and if any other test may set it
# (the verify_race fn itself reads via std::env::var, which is safe).
p.write_text(s)
print('wrapped remove_var in unsafe')
