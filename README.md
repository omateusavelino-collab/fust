# fust-bndes-powerbi

Lê automaticamente os números do **Painel FUST do BNDES** (Power BI público) e publica em `data/fust_bndes.json`, para alimentar a página `fundos-fust.html`.

- `scripts/fetch_fust.py` — extrai e grava o JSON (só biblioteca padrão do Python)
- `scripts/campos.py` — consultas e mapeamento para as variáveis `BN`, `BN_UF`, `BN_PROV` do HTML
- `scripts/dsr.py` — decodificador do formato de resposta do Power BI
- `samples/` + `tests/` — respostas reais do HAR e testes offline
- `.github/workflows/atualizar.yml` — execução diária (dias úteis) e commit automático do JSON
- `snippets/fust_bn_loader.js` — trecho que o HTML usa para ler o JSON

Cada campo em `campos` do JSON indica `tipo` (`verificado` = consulta conferida com o HAR; `candidato` = consulta montada pelo esquema do modelo (ainda não vista no HAR), a validar) e `status` (`ok`, `erro`, `pendente`).

Observação: `acessos` não é extraído (a única visual da HAR está filtrada por Emergências, 487.947); o HTML mantém o valor fixo.
