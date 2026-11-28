# Pendências de homologação (antes de emitir laudo com o motor)

O motor reproduz os enquadramentos históricos (testes `tests/test_acervo.py`). Os itens abaixo **não** estão
homologados e aparecem em `pendencias_homologacao` no JSON. Cada um exige decisão ou conferência do engenheiro.

## Pendências próprias deste módulo

| Código | O que falta | Onde |
|---|---|---|
| `ITEM1_DA_CONFIGURACAO` | Item 1 (caracterização do avaliando) vem do config, padrão 3; o motor não verifica | `item1_caracterizacao` |
| `ITEM3_DA_CONFIGURACAO` | Item 3 (identificação dos dados) vem do config, padrão 2. Grau III exige foto e vistoria no local de **todos** os dados usados. Se houver coluna `conferido`, o motor compara e alerta (`ITEM3_ACIMA_DA_EVIDENCIA`), mas **não altera** a pontuação | `item3_identificacao`, `item3_automatico()` |
| `MICRONUMEROSIDADE_EFEITO_NO_GRAU` | **Verificação implementada na 1.2.0** (Anexo A: ni ≥ 3 / 10% de n / 10; n ≥ 3(k+1)). Quando não atende, o motor alerta, mas **não altera** pontos nem graus. Falta confirmar na norma o efeito exato no enquadramento | `micronumerosidade()` |
| `CODIGOS_ALOCADOS_NAO_DECLARADOS` | Códigos alocados só são verificados se marcados com `"codigo_alocado": true` no config; o motor não os reconhece sozinho. Revisar os configs do acervo | config |
| Importador Caixa | `le_planilha_caixa.py` não foi alterado nem validado; colunas de padrão e conservação deslocadas a partir da amostra 17 da planilha do Alex. Conferir com o relatório do SisDEA antes de usar | `01_Motor/le_planilha_caixa.py` |

## Critérios e evidências ainda não homologados

| Código | Situação |
|---|---|
| `ESTIMATIVA_CENTRAL_DEFINICAO` | Definição mantida no motor: VC = g⁻¹(x₀ᵀb). Com dependente transformada, o SisDEA reporta a "moda" na escala original. Diferença conhecida: 0,03% num caso de referência com dependente `1/y`; centavos num caso com dependente `y` (valores em `tests/acervo/RESULTADOS_REFERENCIA.md`, fora do versionamento). **Decidido em 28/11/2026: laudos Caixa adotam o valor do relatório do SisDEA**; o motor confere. Pendente: definição para laudos particulares e de reforma tributária; fórmula exata da "moda" do SisDEA (para o motor poder calcular as duas e comparar) |
| `ENDERECO_COMPLETO_NAO_VERIFICADO` | Grau III exige rua, número e fonte de todos os dados usados (9.2.1.1) |
| `AMOSTRA_HOMOGENEA_NAO_APLICADA` | Regra 9.2.1.6.1 não implementada |
| `KS_NAO_LILLIEFORS` | KS com média e DP estimados (p-valor otimista) |
| `ARREDONDAMENTO_NAO_APLICADO` | Limite de 1% vem da Parte 1 (2019), **não conferida** |
| `REQUISITOS_GRAU_III` | Laudo completo, análise de sinais e elasticidades, endereços e fontes, valor final = tendência central |
| `EXTRAPOLACAO_DICOTOMICA` (alerta) | Dicotômica fora da amostra é vedada (A.5); o item 4 atual pode não refletir isso (bug 14 do handoff). Enquadramento mantido para reprodutibilidade |
| `ESTIMADO_FORA_DO_DOMINIO` (alerta) | ŷ fora do domínio da inversa (ex.: ŷ < 0 com `y²`). Encontrado em 1 dado de um caso do acervo (dependente `y²`); não afeta o avaliando, mas indica limitação do modelo |

## Decisões registradas

| Data | Decisão |
|---|---|
| 28/11/2026 | Laudos Caixa: o valor central do laudo é o do relatório do SisDEA; a estimativa do motor serve só para conferência |
| 28/11/2026 | Micronumerosidade: verificar sempre; quando não atendida, alertar sem alterar o enquadramento até confirmar o efeito na norma. Regra de trabalho: contar as classes antes de pôr uma dicotômica no modelo |

## Perfis — requisitos a conferir (referências do handoff, não homologadas)

Informe `"perfil"` no config para que o JSON liste os requisitos da finalidade:

- **caixa**: **valor central = relatório do SisDEA** (decisão de 28/11/2026); grau mínimo usual II (conferir norma interna vigente); passagem obrigatória pelo SisDEA (o motor
  não substitui); Ficha de Pesquisa e Laudo, modelo "Simplificado de uso Restrito"; importador Caixa a conferir.
- **reforma_tributaria**: laudo completo; comparação com o valor de referência (LC 214/2025, art. 256); data de
  referência 31/12/2026 no redutor (art. 258); ART, fotos, memória de cálculo, graus; padronizar a citação do
  art. 367 (Decreto 12.955/2026 × Resolução CGIBS 6/2026); rito eletrônico (ato conjunto RFB/CGIBS) pendente.
- **particular**: laudo completo; valor de mercado sem compromisso com mínimos contratuais.
