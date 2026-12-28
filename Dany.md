# Dany — invariantes permanentes

## Path check obrigatório
Antes de qualquer run, validar que `pwd == PROJECT_ROOT`. Registrar PWD, PROJECT_ROOT, timestamp e SHA-256 do relatório da run anterior em `STATE/path-check.md`. Se divergirem, abortar com `blocked-por-workspace` antes de qualquer outra ação.
