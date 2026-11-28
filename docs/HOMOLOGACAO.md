# Pendências de homologação (antes de emitir laudo com o motor)

O motor reproduz os enquadramentos históricos (testes `tests/test_acervo.py`). Os itens abaixo **não** estão
homologados e aparecem em `pendencias_homologacao` no JSON. Cada um exige decisão ou conferência do engenheiro.

## Pendências próprias deste módulo

| Código | O que falta | Onde |
|---|---|---|
| `ITEM1_DA_CONFIGURACAO` | Item 1 (caracterização do avaliando) vem do config, padrão 3; o motor não verifica | `item1_caracterizacao` |
| `ITEM3_DA_CONFIGURACAO` / `ITEM3_POR_EVIDENCIA` | Item 3 pode vir da configuração (1, 2, 3 — enquadramento histórico) ou de `"item3_identificacao": "auto"` (1.4.0): **3 só se todos os dados usados têm `conferido` = 1** (e `foto` = 1, se a coluna existir), senão 2. A coluna é declaração do avaliador: manter fotos e vistoria no Anexo I. Com valor fixo, o motor compara com a evidência e alerta (`ITEM3_ACIMA_DA_EVIDENCIA`) sem alterar a pontuação | `item3_evidencia()` |
| `MICRONUMEROSIDADE_EFEITO_NO_GRAU` | **Verificação implementada na 1.2.0** (Anexo A: ni ≥ 3 / 10% de n / 10; n ≥ 3(k+1)). Quando não atende, o motor alerta, mas **não altera** pontos nem graus. Falta confirmar na norma o efeito exato no enquadramento | `micronumerosidade()` |
| `CODIGOS_ALOCADOS_NAO_DECLARADOS` | Códigos alocados só são verificados se marcados com `"codigo_alocado": true` no config; o motor não os reconhece sozinho. Revisar os configs do acervo | config |
| Importador de relatórios SisDEA | `importa_sisdea.py` (PDF → amostras, config, resultados esperados) conferido em **179 relatórios reais** (28/11/2026): 159 exatos (diferença ≤ 0,01%, só arredondamento), 11 aproximados (≤ 0,7%: avaliando ou dados impressos com poucas casas, sem a seção de projeção), 9 não importados (layout/tabelas que o importador não lê). Limitações: depende do layout do SisDEA Home 1.60; valores impressos com poucas casas (R² pode diferir na 5ª casa) | `01_Motor/importa_sisdea.py` |
| Importador Caixa | `le_planilha_caixa.py` não foi alterado nem validado; colunas de padrão e conservação deslocadas a partir da amostra 17 da planilha do Alex. Conferir com o relatório do SisDEA antes de usar | `01_Motor/le_planilha_caixa.py` |

## Critérios e evidências ainda não homologados

| Código | Situação |
|---|---|
| `ESTIMATIVA_CENTRAL_DEFINICAO` / `LN_Y_MODA_X_MEDIANA` | **Fórmula do SisDEA confirmada (28/11/2026, 13 relatórios reais, diferença ≤ 0,002%; reconfirmada em 159 de 179 relatórios):** com dependente `ln(y)` o SisDEA publica a **moda = exp(ẑ − s²)** (IC e predição × exp(−s²)); com as demais transformações, a inversão direta g⁻¹(ẑ), igual ao motor. O motor mantém a mediana exp(ẑ) como tendência central e informa moda/mediana/média em `estimativa.lognormal`. Em `ln(y)` a diferença moda × mediana pode ser grande (0,9% a 12% nos relatórios conferidos). **Caixa: valor do SisDEA (moda)** — decidido. **Demais perfis: pendente**; a escolha deve ser técnica, única e declarada antes do cálculo, nunca a que favorece o cliente no caso |
| `ENDERECO_INCOMPLETO` / `ENDERECO_COMPLETO_NAO_VERIFICADO` | **Verificação implementada na 1.4.0** (9.2.1.1): rua, número válido e fonte (link/informante) de todos os dados usados. Número aceito da coluna própria ou, se faltar, do endereço após vírgula/"nº". Alerta (grau III) ou aviso (demais), **sem alterar o grau**. Sem coluna de endereço: fica pendente — declarar em `colunas_identificacao` |
| `AMOSTRA_HOMOGENEA_NAO_APLICADA` | Regra 9.2.1.6.1 não implementada |
| `KS_NAO_LILLIEFORS` | KS com média e DP estimados (p-valor otimista) |
| `ARREDONDAMENTO_A_CONFERIR` | **Aplicado na 1.6.0** em `resultado_final`: 3 algarismos significativos (reproduz os laudos do handoff), com conferência do limite de 1% — que vem da Parte 1 (2019), **não conferida** |
| `REQUISITOS_GRAU_III` | Laudo completo, análise de sinais e elasticidades, endereços e fontes, valor final = tendência central |
| `EXTRAPOLACAO_DICOTOMICA` (alerta) | Dicotômica fora da amostra é vedada (A.5); o item 4 atual pode não refletir isso (bug 14 do handoff). Enquadramento mantido para reprodutibilidade |
| `CAIXA_VALOR_DA_MODA` (alerta) | Perfil Caixa com `ln(y)`: lembra que o valor do laudo é a moda do SisDEA, com o valor calculado |
| `ESTIMADO_FORA_DO_DOMINIO` (alerta) | ŷ fora do domínio da inversa (ex.: ŷ < 0 com `y²`). Encontrado em 1 dado de um caso do acervo (dependente `y²`); não afeta o avaliando, mas indica limitação do modelo |

## Decisões registradas

| Data | Decisão |
|---|---|
| 28/11/2026 | Laudos Caixa: o valor central do laudo é o do relatório do SisDEA; a estimativa do motor serve só para conferência |
| 28/11/2026 | Confirmado (não é decisão): SisDEA 1.60 usa a moda exp(ẑ − s²) em `ln(y)`; motor passa a calculá-la (1.3.0) sem mudar a tendência central |
| 28/11/2026 | Endereço completo e item 3: verificar e alertar, sem alterar o enquadramento (mesma regra da micronumerosidade) |
| 28/11/2026 | Micronumerosidade: verificar sempre; quando não atendida, alertar sem alterar o enquadramento até confirmar o efeito na norma. Regra de trabalho: contar as classes antes de pôr uma dicotômica no modelo |

## Perfis — requisitos a conferir (referências do handoff, não homologadas)

Informe `"perfil"` no config para que o JSON liste os requisitos da finalidade:

- **caixa**: **valor central = relatório do SisDEA** (decisão de 28/11/2026); grau mínimo usual II (conferir norma interna vigente); passagem obrigatória pelo SisDEA (o motor
  não substitui); Ficha de Pesquisa e Laudo, modelo "Simplificado de uso Restrito"; importador Caixa a conferir.
- **reforma_tributaria**: laudo completo; comparação com o valor de referência (LC 214/2025, art. 256); data de
  referência 31/12/2026 no redutor (art. 258); ART, fotos, memória de cálculo, graus; padronizar a citação do
  art. 367 (Decreto 12.955/2026 × Resolução CGIBS 6/2026); rito eletrônico (ato conjunto RFB/CGIBS) pendente.
- **particular**: laudo completo; valor de mercado sem compromisso com mínimos contratuais.
