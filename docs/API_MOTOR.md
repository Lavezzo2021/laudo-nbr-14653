# Motor NBR 14653-2 — interface (versão 1.6.0)

O motor `01_Motor/motor_nbr14653.py` é a **fonte de cálculo da regressão**. As versões 1.1.0 a 1.6.0 não alteram nenhuma
conta da versão 1.0.0 (pacote do claude.ai, md5 `20a560fa…`): acrescentam validação, resolução de caminhos,
saída JSON, a função `executar()` (1.2.0) a verificação de micronumerosidade, que só gera alerta, (1.3.0) moda/mediana/média para `ln(y)` (1.4.0) a verificação de endereço completo/fonte e o item 3 por evidência (1.5.0) o saneamento assistido e (1.6.0) o resultado final (arredondamento, extenso, equação não transformada). O relatório em texto e a opção `--busca` produzem saída idêntica à 1.0.0.

## Linha de comando

```bash
python3 01_Motor/motor_nbr14653.py CONFIG.json                       # relatório em texto (como antes)
python3 01_Motor/motor_nbr14653.py CONFIG.json --busca               # + 15 melhores transformações
python3 01_Motor/motor_nbr14653.py CONFIG.json --final               # + valor final arredondado, por extenso e equação não transformada
python3 01_Motor/motor_nbr14653.py CONFIG.json --saneamento          # + sugestão de exclusões por resíduo (não altera nada)
python3 01_Motor/motor_nbr14653.py CONFIG.json --graficos            # + aderencia.png e residuos.png na pasta do config
python3 01_Motor/motor_nbr14653.py CONFIG.json --json                # JSON no lugar do texto
python3 01_Motor/motor_nbr14653.py CONFIG.json --saida-json r.json   # texto na tela + JSON em arquivo
```

Pode ser executado de qualquer diretório. Código de saída: `0` sucesso; `1` erro de configuração ou de amostras
(mensagem em `stderr`, sem traceback); `2` uso incorreto. Avisos (ex.: chave desconhecida no config) e ALERTAS (micronumerosidade não atendida, código ou dicotômica
fora da amostra) vão para `stderr`; o relatório em `stdout` continua idêntico ao da 1.0.0.

## Resolução do caminho de `"amostras"` (precedência)

1. **Caminho absoluto** — usado como está; erro se o arquivo não existir.
2. **Relativo à pasta do config** — padrão dos trabalhos em `Laudos/<trabalho>/` (`"amostras": "amostras.csv"`).
3. **Relativo à raiz do projeto** (pasta acima de `01_Motor/`) — compatibilidade com `02_Configs/`, que apontam
   para `03_Amostras/...`.

O diretório de execução (*cwd*) **não** é consultado (na 1.0.0 era; os configs do acervo continuam funcionando
pelas regras 2 e 3). Se 2 e 3 existirem e forem arquivos diferentes, o motor recusa por **ambiguidade** e pede
caminho absoluto. Se nenhum existir, a mensagem lista os caminhos tentados. A origem usada sai no JSON em
`entradas.amostras.resolucao` (`absoluto`, `pasta_do_config`, `raiz_do_projeto` ou `dataframe`).

## Interface Python (para o aplicativo)

```python
import sys; sys.path.insert(0, '<projeto>/01_Motor')
import motor_nbr14653 as motor

resultado = motor.executar('Laudos/<trabalho>/config.json')           # por caminho
resultado = motor.executar(cfg_dict, config_path='…/config.json')     # dict + base para "amostras"
resultado = motor.executar(cfg_dict, amostras=dataframe)              # dict + DataFrame já carregado
resultado = motor.executar(cfg, busca_modelos=True)                   # inclui 'busca' (15 modelos)
resultado = motor.executar(cfg, sanear=True)                          # inclui 'saneamento' (sugestão, nada é alterado)
```

- **Entrada:** config no formato abaixo (caminho ou `dict`); opcionalmente `amostras` (`pandas.DataFrame`) e `raiz`.
- **Saída:** `dict` JSON-serializável (sem NaN/Infinity), esquema `laudo-nbr14653/resultado` versão `1.5`.
- **Erros:** `motor.ErroConfiguracao` e `motor.ErroAmostras` (ambos subclasses de `ValueError`); `str(e)` traz
  todos os problemas e `e.erros` a lista.
- Funções auxiliares públicas: `carrega_config`, `validar_config`, `resolve_amostras`, `carrega_amostras`,
  `validar_amostras`, `avaliar` (dicionário interno da 1.0.0), `resultado_json`, `busca`, `graficos`, `relatorio_txt`.
- O módulo **não** cria telas e **não** substitui o SisDEA nem a rotina institucional da Caixa.

## Configuração (`config.json`)

| Campo | Obrigatório | Regra validada |
|---|---|---|
| `amostras` | sim | texto; caminho do CSV (ou `.xlsx` do Banco de Amostras) |
| `titulo` | não | texto |
| `coluna_habilitado` | não (`habilitado`) | coluna com 0/1 em todas as linhas |
| `dependente.nome`, `.coluna` | sim | texto |
| `dependente.transf` | sim | `y`, `1/y`, `ln(y)`, `y²`, `√y`, `1/y²`, `1/√y` |
| `dependente.unitario` | não (`true`) | booleano; se true, total = unitário × área do avaliando |
| `coluna_area_unitario` | não (`area_privativa`) | chave presente em `avaliando`, número finito > 0 |
| `variaveis[]` | sim (≥ 1) | `nome`, `coluna` (sem repetição, ≠ dependente), `transf` ∈ `x`, `1/x`, `ln(x)`, `x²`, `√x`, `1/x²`, `1/√x` |
| `variaveis[].dicotomica` | não | booleano; dicotômica só `x`, valores 0/1, não constante |
| `variaveis[].codigo_alocado` | não | booleano; variável em escala 1, 2, 3… (valores inteiros); não pode ser dicotômica. Ativa a micronumerosidade por código e o alerta de código fora da amostra (A.6) |
| `variaveis[].sinal_esperado` | não | `"+"` ou `"-"` |
| `avaliando` | sim | valor numérico finito para cada coluna; dentro do domínio da transformação |
| `item1_caracterizacao` | não (3) | 1, 2 ou 3 — **definido pelo avaliador, não verificado** |
| `item3_identificacao` | não (2) | 1, 2, 3 (fixo, histórico) ou `"auto"`: 3 se todos os dados usados têm `conferido` = 1 (e `foto` = 1, se existir), senão 2 |
| `colunas_identificacao` | não | `{endereco, numero, fonte, conferido, foto}` → nomes de coluna (`fonte` pode ser lista). Sem isso, reconhece `endereco`/`rua`, `numero`/`num`, `link`/`url`/`href`/`informante`/`adv`/`telefone`, `conferido`, `foto` |
| `perfil` | não | `caixa`, `reforma_tributaria` ou `particular` (lista requisitos a conferir) |

NaN/Infinity no JSON são rejeitados. Chaves desconhecidas geram aviso, não erro.

**Amostras:** colunas `id`, `coluna_habilitado`, dependente e variáveis. Nos dados habilitados: números finitos,
domínio da transformação respeitado (`ln`/`√` > 0; inversas ≠ 0), dicotômicas 0/1, ids únicos, n > k+1 e matriz
do modelo de posto completo. Dados desabilitados não são verificados.

## Resultado JSON (esquema 1.5)

| Chave | Conteúdo |
|---|---|
| `esquema`, `esquema_versao`, `motor{nome, versao, base}`, `gerado_em` | identificação |
| `entradas` | título, perfil, caminho e SHA-256 do config e das amostras, regra de resolução |
| `amostra` | `n_total`, `n_efetiva`, `k`, ids utilizados e desabilitados |
| `modelo` | dependente e variáveis com transformação, equação transformada, `equacao_nao_transformada{forma, texto}` (A.9), graus de liberdade |
| `coeficientes[]` | b, erro-padrão, t, significância (%), VIF, elasticidade no avaliando (%) |
| `diagnosticos` | R, R², R² ajustado, F e significância, erro-padrão, normalidade (±1/±1,64/±1,96 e KS), outliers, sinais, extrapolação, `micronumerosidade` (Anexo A: n mínimo geral, limite por característica, contagem e `atende` por classe), `identificacao_dados` (9.2.1.1: colunas usadas, ids sem endereço/número/fonte, `atende_grau_iii`), `classes_dicotomicas` (legado 1.0), `por_dado` (observado, estimado, resíduo padronizado, alavancagem, Cook) |
| `estimativa` | definição adotada, área, valor unitário e total centrais; `lognormal` (só `ln(y)`): `s2`, fatores e, para unitário e total, `moda` (central, IC 80%, predição — **critério do SisDEA**), `mediana` (= central do motor) e `media` |
| `intervalo_confianca_80` | mín./máx. unitário e total, amplitude total/inferior/superior (%) — base do grau de precisão |
| `intervalo_predicao_80` | campo próprio, informativo; não entra no enquadramento |
| `campo_arbitrio` | ±15% (unitário e total) |
| `fundamentacao` | pontos dos itens 1–6 com `origem` (`calculado`/`configuracao`) e `homologado`; total e grau; `micronumerosidade{atende, considerada_no_grau: false}`; `requisitos_grau_iii{endereco_e_fonte, item3_evidencia, considerados_no_grau: false}`; item 3 com `origem` `configuracao`/`evidencia`/`auto_sem_evidencia` |
| `precisao` | amplitude e grau (Tabela 5) |
| `resultado_final` | `base` (central do motor; em Caixa com `ln(y)`, a moda), `valor_calculado`, `valor_arredondado` (3 algarismos significativos), `diferenca_arredondamento_pct`, `dentro_do_limite` (1%), `extenso`, `unitario_equivalente`, `texto` ("R$ … (… reais)"), graus |
| `alertas[]` | `{codigo, nivel, mensagem}` — dicas para subir de grau, extrapolação, dados fora do domínio etc. |
| `pendencias_homologacao[]` | `{codigo, mensagem}` — o que precisa de validação antes da emissão (docs/HOMOLOGACAO.md) |
| `busca[]` | só com `--busca`/`busca_modelos=True` |
| `saneamento` | só com `--saneamento`/`sanear=True`: critério, `original`, `passos[]` (id, resíduo/DP, Cook, antes/depois com valor, R², pontos e graus, `variacao_valor_pct`, `sobe_grau`), `excluidos_sugeridos`, `final`, `influencia_outliers_originais[]` (cada outlier retirado sozinho), `restam_outliers`, `avisos`, `aplicado: false` |

Histórico do esquema: **1.0** (motor 1.1.0); **1.1** (motor 1.2.0) acrescenta `diagnosticos.micronumerosidade` e
`fundamentacao.micronumerosidade` (compatível); **1.2** (motor 1.3.0) acrescenta `estimativa.lognormal`; **1.3** (motor 1.4.0) acrescenta `diagnosticos.identificacao_dados` e `fundamentacao.requisitos_grau_iii`; **1.4** (motor 1.5.0) acrescenta `saneamento` opcional; **1.5** (motor 1.6.0) acrescenta `resultado_final` e `modelo.equacao_nao_transformada` (compatíveis). Mudança incompatível ⇒ incrementar o número principal.

## Micronumerosidade (Anexo A)

Limite por característica: ni ≥ 3 (n ≤ 30); ni ≥ 10% de n (30 < n ≤ 100); ni ≥ 10 (n > 100), com n = dados usados.
Também confere n ≥ 3(k+1). Dicotômicas: classes 0 e 1. Códigos alocados: cada valor observado (é preciso marcar
`codigo_alocado: true`). Se não atender: alerta `MICRONUMEROSIDADE_NAO_ATENDIDA` e pendência
`MICRONUMEROSIDADE_EFEITO_NO_GRAU`. **Pontos e graus não são alterados** (enquadramento histórico reproduzível).

## Importador de relatórios SisDEA (`01_Motor/importa_sisdea.py`)

```bash
python3 01_Motor/importa_sisdea.py RELATORIO.pdf PASTA_SAIDA [--conferir]
```

Lê o PDF do SisDEA Home 1.60 (exige `pdftotext`, pacote poppler-utils) e grava em `PASTA_SAIDA`:
`amostras.csv` (seção 17), `config.json` (transformações da seção 10, avaliando da seção 18, `perfil: caixa`) e
`sisdea_esperado.json` (estatísticas, regressores e estimativas publicados). Com `--conferir`, roda o motor e grava
`conferencia.json` (motor × SisDEA). Em Python: `importa(pdf, pasta)`, `importa_texto(txt, pasta)`, `conferir(pasta)`.

Tratamentos: dicotômicas 1/2 do SisDEA → 0/1 (o intercepto muda, a estimativa não); avaliando exibido com 2 casas
(0,67) → código exato da escala (0,6680) quando não há ambiguidade; área do avaliando = total ÷ unitário publicados;
valores exatos do avaliando lidos de "Dados para a projeção de valores" quando existe; dependente identificada pela
tabela de resíduos (seção 13, na escala original ou transformada); variáveis pelos rótulos da seção 4 conferidos
pelos t da seção 10 — como alguns relatórios trazem a seção 4 com rótulos trocados, o importador testa as
permutações das colunas e fica com a que reproduz os t publicados (com aviso). Erros de leitura: `ErroImportacao`.
Conferido em 179 relatórios reais: 159 exatos, 11 aproximados (≤ 0,7%), 9 não lidos.
**Os relatórios têm endereços, informantes e telefones: a pasta de saída é acervo real (fora do git).**

## Saneamento assistido

Regra do projeto: até **2 rodadas**, **um dado por vez**, sempre o de maior |resíduo padronizado| acima de 2.
O motor **só simula**: não altera a base nem o config (`aplicado: false`). Para cada passo, mostra o valor com e sem o
dado, R², graus e distância de Cook, e também o efeito de retirar sozinho cada outlier do modelo original. Se uma
exclusão sugerida subir o grau, o passo é marcado `sobe_grau` e sai o aviso da regra 8 (nunca excluir só para subir o
grau). Para aplicar, o avaliador marca `habilitado = 0` no dado, registra a justificativa (coluna `motivo_exclusao`) e
informa no laudo o valor com e sem o dado.

## Resultado final e apresentação (`01_Motor/apresentacao.py`)

- `arredonda(valor)`: 3 algarismos significativos (prática dos laudos do projeto: 720.018,63 → 720.000;
  7.811.075,53 → 7.810.000), conferindo o limite de 1% (Parte 1 — a conferir). Diferença máxima: 0,5%.
- `reais_extenso(valor)`: "sete milhões, oitocentos e dez mil reais"; "sete milhões de reais"; centavos quando houver.
- `equacao_nao_transformada(cfg, b)`: `ln(y)` vira produto (`x^b` para `ln(x)`, `e^(b·g(x))` para as demais);
  as outras transformações viram `y = g⁻¹(b0 + Σ b·g(x))`.
