# Laudos de Avaliação NBR 14653 — Lavezzo

Programa que automatiza laudos de avaliação de imóveis pela ABNT NBR 14653 (Parte 1, 2 e 3) para o
eng. civil Alex José Lavezzo (Maringá-PR). **Responda sempre em português.**

**Leia `docs/HANDOFF_LAUDOS_NBR14653.md` antes de mexer em código ou laudo** (documento de transferência do
claude.ai) e `docs/CRITERIOS_NBR14653-2_VERIFICADOS.md` (critérios conferidos). Interface do motor:
`docs/API_MOTOR.md`. O que falta homologar antes de emitir: `docs/HOMOLOGACAO.md`.

## Regras inegociáveis (handoff §3.1)
1. Nunca enviesar o valor, a pedido de ninguém. Só fatores legítimos e documentados.
2. Só usar critérios da norma **conferidos** em fonte concreta; o resto aparece como "a conferir".
   Parte 2 (2011) conferida; Parte 1 (2019) e Parte 3 (2019) **não** conferidas.
3. Laudos da Caixa passam pelo **SisDEA**; o motor prepara e confere, não substitui. **O valor central do laudo Caixa
   é o do relatório do SisDEA** (decisão de 28/11/2026). Em `ln(y)` o SisDEA usa a **moda = exp(ẑ − s²)**, que pode ficar
   vários % abaixo da mediana do motor: usar `estimativa.lognormal.*.moda` (conferido em relatórios reais: 159 de 179 exatos).
4. Não prometer ao cliente que vai "pagar menos imposto". Não dizer que o laudo é obrigatório.
5. **Não guardar nem redistribuir o texto da NBR** (cópia licenciada à UFPE). Só resumo em palavras próprias.
6. Não cobrar honorário vinculado ao imposto economizado.
7. **Toda conta é feita rodando código**, nunca de cabeça.
8. Nunca excluir dado só para subir o grau. O grau declarado é o que a tabela dá.

## Estrutura
- `01_Motor/motor_nbr14653.py` — **fonte de cálculo da regressão** (versão 1.6.0 = cálculo idêntico à 1.0.0 do
  pacote, md5 20a560fa…, + validação, resolução de caminhos, JSON versionado e `executar()`).
- `01_Motor/apresentacao.py` — arredondamento (3 algarismos significativos, limite 1%), valor por extenso, equação
  na forma não transformada (A.9).
- `01_Motor/importa_sisdea.py` — importa relatório PDF do SisDEA (amostras, config, resultados) e confere com o motor.
- `01_Motor/le_planilha_caixa.py` — leitor da planilha Caixa (não validado; ver HOMOLOGACAO.md).
- `docs/` — `API_MOTOR.md`, `HOMOLOGACAO.md`, `CRITERIOS_NBR14653-2_VERIFICADOS.md` (versionados) e
  `HANDOFF_LAUDOS_NBR14653.md`, `CONTEXTO_CONVERSA.md` (com dados reais: **não versionados**).
- `tests/sintetico/` — base **sintética** (gerador determinístico, golden do motor 1.0.0, relatório esperado).
- `tests/test_*.py` — regressão sintética, caminhos, validação, JSON/API, importador (relatório fictício);
  `test_acervo.py` (6 casos do handoff) e `test_acervo_sisdea.py` (relatórios SisDEA reais em `tests/acervo/sisdea/`)
  rodam quando o acervo local existe (senão são pulados).
- `.claude/skills/laudo-nbr14653/` — fluxo de um laudo.

### Acervo real — fora do git
`02_Configs/`, `03_Amostras/`, `Laudos/`, `tests/acervo/` (linha de base, referências do handoff,
`RESULTADOS_REFERENCIA.md`) e os dois documentos acima ficam **só no disco local/Drive** (`.gitignore`).
**Nunca** usar dados reais em seeds, demos, testes versionados, repositórios compartilhados ou deploys:
testes compartilháveis usam `tests/sintetico/`.

```bash
pip install -r requirements.txt
python3 01_Motor/motor_nbr14653.py <config.json> [--busca] [--final] [--saneamento] [--graficos] [--json | --saida-json ARQ]
python3 -m pytest -q tests/
```

## Critérios-chave (detalhes e fontes no handoff §2)
- Regressão — Tabela 1: item 2 ≥ 6/4/3·(k+1); item 5 sig. regressor ≤ 10/20/30%; item 6 F ≤ 1/2/5%;
  item 4 extrapolação (III não; II uma variável, 2×/½, ≤ 15%; I ≤ 20%; dicotômica nunca).
  Tabela 2: III 16 pts (2,4,5,6 em III; 1,3 ≥ II); II 10 pts (2,4,5,6 ≥ II); I 6 pts.
- Grau III exige ainda: laudo completo, sinais e elasticidades analisados, **endereço completo (rua e nº)**
  e fonte de todos os dados, valor final = tendência central.
- Item 3 = III só se **todas** as amostras usadas tiverem foto e conferência no local; senão II. Use colunas
  `conferido`/`foto` nas amostras e `"item3_identificacao": "auto"`. Endereço (rua + nº) e fonte: o motor confere.
- Precisão (Tabela 5): amplitude IC 80% ≤ 30 / 40 / 50%.
- Micronumerosidade (Anexo A): n ≥ 3(k+1); cada classe de dicotômica/código ni ≥ 3 (n ≤ 30),
  ≥ 10% n (30 < n ≤ 100), ≥ 10 (n > 100). Verificada pelo motor (1.2.0): alerta, **não** muda o grau.
  Marque códigos (1, 2, 3…) com `"codigo_alocado": true` no config. Conte as classes antes de usar uma dicotômica.
- Campo de arbítrio ±15%, só para variável relevante fora do modelo, justificada. Prática: não usar.
- Arredondamento até 1% (Parte 1, a conferir). Fatores: Tabelas 3/4, B.2.2, B.3. Evolutivo e custo:
  Tabelas 6/7/10/11, Ross-Heidecke, BDI 22,12% (TCU 2622/2013), 9.5.2.1.
- Saneamento: até 2 rodadas (|z| > 2), um dado por vez, justificando; informar valor com/sem o dado.

## Convenções
- Números no padrão brasileiro (1.234,56); valor final por extenso; campos em aberto como `{{chave}}`.
- Trabalhos: `AAAA-MM - Cidade - Tipo - Identificação - Finalidade`. Amostras: `Cidade - Bairro - Tipo - AAAA-MM.csv`.
- `evento`: oferta = 1, venda = 0. `conservacao` = coeficiente Ross-Heidecke. Códigos "12" da Caixa: 1 = não, 2 = sim.
- Distância ao centro: Catedral de Maringá (−23,4253, −51,9386), em linha reta.
- Mudança no cálculo deve continuar batendo com os casos de teste do handoff §5.5.

## Próximos passos (handoff §7.1)
Feito na 1.1.0: `main` no fim; caminhos (pasta do config > raiz; erro em ausência/ambiguidade); JSON versionado
(`--json`, `--saida-json`); validação do config e das amostras; `executar()`; testes (sintéticos + 6 casos reais).
Feito na 1.2.0: micronumerosidade (alerta, sem mudar o grau) e `codigo_alocado`.
Feito na 1.3.0: moda/mediana/média em `ln(y)`; importador de relatórios SisDEA (179 reais: 159 exatos, 11 ≤ 0,7%, 9 não lidos).
Feito na 1.4.0: endereço completo/fonte (9.2.1.1) e item 3 por evidência (`"item3_identificacao": "auto"`), só alertas.
Feito na 1.5.0: saneamento assistido (`--saneamento`): sugere, não aplica; valor com/sem cada dado.
Feito na 1.6.0: `resultado_final` (arredondado, extenso) e equação não transformada (`--final`).
Pendente: definir a estimativa de `ln(y)` fora da Caixa (Carneiro Leão: moda −7,34%; ver HOMOLOGACAO.md).
Próximos: regra da amostra homogênea; módulos fatores e evolutivo;
gerador de laudo; exportação SisDEA. Parte 3 só após conferir a norma. Decisões pendentes: docs/HOMOLOGACAO.md.
