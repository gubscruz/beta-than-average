# Relatório em LaTeX

`main.tex` é a versão diagramada do relatório final. O arquivo usa formato horizontal 16:9 e deve gerar exatamente cinco páginas.

`main.pdf` é a compilação de validação versionada. Gere-o novamente sempre que o texto ou as figuras mudarem.

Os PNGs em `assets/` são cópias para impressão dos SVGs reproduzíveis em `docs/assets/`. Para atualizar as figuras, execute primeiro o pipeline de figuras descrito no README principal e depois regenere as cópias em alta resolução.

Compile com XeLaTeX ou Tectonic:

```bash
cd docs/latex
tectonic main.tex
pdfinfo main.pdf | grep Pages
```

O PDF de entrega deve ser renomeado com a chave fornecida pelo desafio. Antes do envio, confirme cinco páginas, proporção 16:9, anonimato e legibilidade em tela cheia.
