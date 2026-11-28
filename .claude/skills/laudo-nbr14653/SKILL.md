---
name: laudo-nbr14653
description: Fluxo de laudo de avaliação de imóvel pela NBR 14653 (urbano por regressão, fatores ou evolutivo; rural) usando o motor do projeto — coletar e sanear amostras, montar config, buscar modelo, enquadrar graus, redigir o laudo. Use quando o usuário pedir para avaliar um imóvel, rodar/ajustar um modelo, analisar amostras, revisar um laudo reprovado ou montar uma proposta.
---

# Laudo NBR 14653 — fluxo

Referência completa: `docs/HANDOFF_LAUDOS_NBR14653.md`. Regras inegociáveis: CLAUDE.md.

1. **Documentação**: matrícula (girar + OCR se escaneada), cadastro municipal, Ficha Técnica do
   Geoprocessamento de Maringá (zona, CA, TO), alvará. Definir finalidade (Caixa, reforma tributária,
   particular) — reforma tributária = sempre laudo completo.
2. **Escolher método**: regressão (preferencial); fatores se poucos dados; evolutivo para casa antiga
   em região onde as ofertas são de casas novas, sem idade nem conservação nos anúncios (regressão com R² baixo e sinal incoerente).
3. **Pasta do trabalho**: `Laudos/AAAA-MM - Cidade - Tipo - Identificação - Finalidade/` com documentos, CSV e config (copiar de `02_Configs/` ou de um laudo anterior). Perguntar ao Alex só o que não estiver nos documentos.
4. **Amostras**: ZAP/VivaReal, Imovelweb, OLX, imobiliárias (ir devagar: 429/403). Exigir rua e número
   para grau III. Descartar e documentar: duplicatas (mesmo bairro), leilões, preços incompatíveis,
   possível anúncio do próprio avaliando, compra do próprio imóvel. Recorte com critérios objetivos.
5. **Config + busca**: `python3 01_Motor/motor_nbr14653.py <config> --busca`; escolher modelo com todos os
   regressores ≤ 10%, sinais coerentes, boa normalidade, VIF < 10. Ver o alerta de micronumerosidade do motor
   (contar as classes de cada dicotômica antes de incluí-la; marcar códigos com `codigo_alocado`) e que dependente e `coluna_area_unitario` usam a mesma área.
6. **Avaliação**: rodar sem `--busca`, com `--graficos` (Anexo II). Saneamento: rodar `--saneamento` (até 2 rodadas, um dado por vez,
   |z| > 2) e só excluir com justificativa do próprio dado (`motivo_exclusao`), informando o valor com/sem o dado. Item 3: preencher `conferido`/`foto` nas amostras e usar `"item3_identificacao": "auto"`. Ver os alertas de endereço
   completo/fonte (ENDERECO_INCOMPLETO) antes de declarar grau III.
7. **Graus**: declarar exatamente o que a tabela dá; usar as dicas do motor para dizer o que falta.
8. **Laudo**: estrutura do handoff §4 (valor em destaque na 1ª linha; diagnóstico de mercado
   específico; equação também na forma não transformada; gráficos observado × estimado e resíduos;
   arredondamento ≤ 1%; valor por extenso; anexos I–VII). Caixa: conferir no SisDEA.
9. Toda conta rodando código. Nunca enviesar o valor.
