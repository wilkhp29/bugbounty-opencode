# Privacidade dos relatórios locais

Em 28/12/2026, a correção local restringiu 23 relatórios Markdown e um
diretório. Após a intervenção, os 81 relatórios estavam em modo 0600 e
os seis diretórios em 0700, com ACL padrão para acesso exclusivo do dono.
A contagem descreve o momento da correção.

O Git não transporta essas permissões nem as ACLs. Em um clone novo no
Linux com ACLs POSIX, execute na raiz do projeto antes de gerar relatórios.
O comando abaixo só configura uma pasta nova. Se STATE já existir, ele para
sem substituir permissões de uma pasta que pode ser compartilhada.

~~~sh
mkdir -m 0700 STATE && setfacl -m d:u::rwx,d:g::---,d:o::--- STATE
~~~

Confira com `getfacl -p STATE`. Grupo e outros devem aparecer com `---`
tanto nas entradas de acesso quanto nas entradas default. A ACL padrão
vale para arquivos e diretórios criados dentro da pasta. Ela não corrige
arquivos já existentes, movidos de outro local ou alterados depois da criação.

Para revisar uma árvore privada existente, liste somente modos e contagens.

~~~sh
find -P STATE -type d -printf '%m\\n' | sort | uniq -c
find -P STATE -type f -name '*.md' -printf '%m\\n' | sort | uniq -c
~~~

Para cada diretório privado sob sua titularidade, confira a ACL existente
antes de aplicar `chmod 0700` e a ACL padrão acima. Para cada relatório
privado regular sem links adicionais, aplique `chmod 0600`. Preserve políticas
de compartilhamento intencionais. Os relatórios devem permanecer fora do Git.
