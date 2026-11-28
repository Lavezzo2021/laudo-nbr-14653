# NBR 14653-2:2011 — critérios conferidos no texto oficial (27/11/2026)

Resumo de trabalho, com as minhas palavras. Não substitui a norma. Os números entre parênteses são os itens da norma.

## Regressão linear — Tabela 1 (pontos: grau III = 3, II = 2, I = 1)
| Item | Grau III | Grau II | Grau I |
|---|---|---|---|
| 1. Caracterização do avaliando | Completa quanto a todas as variáveis analisadas | Completa quanto às variáveis usadas no modelo | Situação paradigma |
| 2. Dados efetivamente usados | ≥ 6(k+1) | ≥ 4(k+1) | ≥ 3(k+1) |
| 3. Identificação dos dados | Todos os dados e variáveis analisados, **com foto e características observadas no local pelo autor** | Todos os dados e variáveis analisados | Só os dados e variáveis usados |
| 4. Extrapolação | Não admitida | Uma variável; avaliando ≤ 2× o limite superior e ≥ metade do inferior; valor ≤ 15% além da fronteira | Mesmas regras, várias variáveis, ≤ 20% |
| 5. Significância de cada regressor (bicaudal) | ≤ 10% | ≤ 20% | ≤ 30% |
| 6. Significância do modelo (F) | ≤ 1% | ≤ 2% | ≤ 5% |

**Tabela 2 (enquadramento):**
- Grau III: ≥ 16 pontos, com os itens 2, 4, 5 e 6 em grau III e os demais pelo menos em II.
- Grau II: ≥ 10 pontos, com os itens 2, 4, 5 e 6 pelo menos em II.
- Grau I: ≥ 6 pontos.

**Grau III também exige (9.2.1.1):**
- laudo completo;
- análise do modelo com coerência dos sinais e **elasticidades no ponto de estimação**;
- **endereços completos** dos dados usados, e as fontes;
- adoção da tendência central.

**Outras regras:**
- **Ajustes prévios permitidos (9.2.1.2 e 9.2.1.3):** conversão a prazo/à vista, moeda, área equivalente e luvas. Também é permitido **um único** fator prévio fundamentado, por exemplo o fator de oferta.
- **Amostra homogênea (9.2.1.6.1):** os itens 3 e 4 só valem em grau III; os itens 5 e 6 recebem grau III.
- **Micronumerosidade (Anexo A):** n ≥ 3(k+1). Para cada característica de variável dicotômica ou código, ni ≥ 3 se n ≤ 30; ni ≥ 10% de n se 30 < n ≤ 100; ni ≥ 10 se n > 100.
- **Outros testes (A.3):** significância máxima de 10%. Usar o R² ajustado (A.4).
- **Dicotômicas (A.5):** vedada a extrapolação ou interpolação.
- **Códigos alocados (A.6):** escala 1, 2, 3…; extrapolação vedada.
- **Outliers (A.2.1.6):** investigar com gráficos de resíduos, distância de Cook ou de Mahalanobis. A retirada deve ser justificada.
- **Apresentação (A.9):** a variável dependente deve ser apresentada **na forma não transformada**.

## Tratamento por fatores — Tabela 3
| Item | Grau III | Grau II | Grau I |
|---|---|---|---|
| 1. Caracterização | Completa quanto a todos os fatores analisados | Completa quanto aos fatores usados | Situação paradigma |
| 2. Dados efetivamente usados | ≥ 12 | ≥ 5 | ≥ 3 |
| 3. Identificação | Todas as características, **com foto e observadas pelo autor** | Todas as características analisadas | Características dos fatores usados |
| 4. Intervalo do conjunto de fatores | 0,80 a 1,25 | 0,50 a 2,00 | 0,40 a 2,50 (com menos de 5 dados: 0,80 a 1,25) |

**Tabela 4 (enquadramento):**
- Grau III: ≥ 10 pontos, com os itens 2 e 4 em grau III e os demais pelo menos em II.
- Grau II: ≥ 6 pontos.
- Grau I: ≥ 4 pontos.

**Grau III também exige (9.2.2.1):** laudo completo, **endereços completos** e fontes, e valor final igual à tendência central.

**Fatores (8.2.1.4.2):**
- Devem vir de metodologia científica.
- Precisam ser publicados por entidade técnica, universidade ou órgão com registro CONFEA/CREA, **ou** deduzidos pelo próprio avaliador, com a metodologia e os cálculos anexados ao laudo.
- Devem ter validade temporal e regional definida e ser revistos no máximo a cada 4 anos.

**Anexo B:**
- **B.2.2:** só é dado semelhante aquele em que **cada fator** fica entre 0,50 e 2,00.
- **B.3 (saneamento):** usar critério estatístico consagrado, retirando **um dado por vez**, a partir do mais distante da média. Pode-se reintroduzir dados já retirados.

## Precisão — Tabela 5 (regressão e fatores)
Amplitude do intervalo de confiança de 80% em torno da tendência central:
- grau III: ≤ 30%;
- grau II: ≤ 40%;
- grau I: ≤ 50%.

Acima de 50%, não há classificação, e é preciso justificar com o diagnóstico de mercado.

## Campo de arbítrio (8.2.1.5)
- É de ±15% em torno da tendência central.
- Só pode ser usado para variáveis relevantes que ficaram fora do modelo, com justificativa.
- Se os ±15% não bastarem, o modelo não atinge o grau I.
- Não se confunde com o intervalo de confiança de 80%.

## Ainda não conferido
- O limite de 1% no arredondamento (Parte 1, que não está nesta cópia).
- Toda a Parte 3 (rurais).
