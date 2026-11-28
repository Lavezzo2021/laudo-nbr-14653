"""Gera o TEXTO de um relatório no layout do SisDEA Home 1.60 (como sai do `pdftotext -layout`), com dados
FICTÍCIOS, para testar o importador sem usar relatórios reais. Reproduz as armadilhas encontradas nos PDFs:
nome de variável quebrado em duas linhas, dicotômica codificada 1/2, avaliando com 2 casas decimais,
tabela de dados partida entre páginas (com rodapé no meio) e colunas Moda/Mediana/Média para ln(y).

Uso: python3 tests/sintetico/gera_relatorio_sisdea.py  -> grava relatorio_sisdea_ficticio.txt nesta pasta."""
import math, sys
from pathlib import Path
import numpy as np, pandas as pd

AQUI = Path(__file__).resolve().parent
CODIGOS = [1.0, 0.9968, 0.9748, 0.9191, 0.8190, 0.6680]


def dados(semente=2026, n=40):
    rng = np.random.default_rng(semente)
    d = pd.DataFrame({'id': range(1, n + 1),
                      'area_terreno': rng.uniform(150, 600, n).round(2),
                      'area_privativa': rng.uniform(60, 250, n).round(2),
                      'dist_centro': rng.uniform(0.4, 6.0, n).round(2),
                      'conservacao': rng.choice(CODIGOS, n),
                      'suite12': rng.integers(1, 3, n),                     # 1 = não, 2 = sim (padrão SisDEA)
                      'cub': rng.choice([2581.39, 3231.18, 3953.60], n)})
    ln_vu = (7.2 + 0.10 * np.log(d.area_terreno) - 0.35 * np.log(d.area_privativa) - 0.08 * d.dist_centro
             + 0.9 * (d.conservacao - 0.8) + 0.07 * (d.suite12 - 1) + 0.0002 * d.cub)
    d['valor_unitario'] = np.exp(ln_vu + rng.normal(0, 0.08, n)).round(2)
    d['desab'] = False
    d.loc[[4, 21], 'desab'] = True
    return d


AVALIANDO = {'area_terreno': 300.0, 'area_privativa': 120.0, 'dist_centro': 2.5, 'conservacao': 0.9191,
             'suite12': 2, 'cub': 3231.18}
VARS = [('Área do terreno', 'area_terreno', 'ln(x)'), ('Área privativa', 'area_privativa', 'ln(x)'),
        ('Distância ao centro', 'dist_centro', 'x'), ('Estado de conservação', 'conservacao', 'x'),
        ('Suíte', 'suite12', 'x'), ('Padrão construtivo - CUB', 'cub', 'x')]


def b(v, d=2):
    s = f'{v:,.{d}f}'
    return s.replace(',', 'X').replace('.', ',').replace('X', '.')


def modelo(d):
    """Ajusta com o motor (suíte convertida para 0/1) para obter os números que o 'SisDEA' publicaria."""
    sys.path.insert(0, str(AQUI.parents[1] / '01_Motor'))
    import motor_nbr14653 as m
    x = d.copy(); x['suite'] = x.suite12 - 1; x['habilitado'] = (~x.desab).astype(int)
    cfg = {'amostras': 'x.csv', 'dependente': {'nome': 'Valor unitário', 'coluna': 'valor_unitario', 'transf': 'ln(y)'},
           'coluna_area_unitario': 'area_privativa',
           'variaveis': [{'nome': n, 'coluna': 'suite' if c == 'suite12' else c, 'transf': t,
                          **({'dicotomica': True} if c == 'suite12' else {})} for n, c, t in VARS],
           'avaliando': dict(AVALIANDO, suite=AVALIANDO['suite12'] - 1)}
    return m.avaliar(cfg, x), m.estimativas_lognormal(m.avaliar(cfg, x), cfg)


def texto(d):
    r, ln = modelo(d)
    f, u = r['fit'], d[~d.desab]
    rod = '\n                                                    SisDEA Home – Versão 1.60\n\n' \
          '                                    www.pellisistemas.com.br| www.pellisistemas.com.br/wiki\n' \
          'Relatórios Estatísticos – Regressão Linear\n\n'
    L = ['Relatórios Estatísticos – Regressão Linear', '', '1)       INFORMAÇÕES BÁSICAS:',
         '  Autor: Avaliador Fictício', '  Modelo: Caso fictício de teste do importador   Data do modelo: segunda-feira, 1 de junho de 2026',
         '', '2)       INFORMAÇÕES COMPLEMENTARES:', f'  Total de dados: {len(d)}', f'  Dados utilizados no modelo: {len(u)}',
         '', '3)       DESCRIÇÃO DAS VARIÁVEIS:', '',
         ' Nome                  Tipo        Classificação   Descrição da varável                     Habilitada',
         ' Endereço              Texto       Texto           Endereço completo do imóvel              Sim',
         ' Área do terreno       Numérica    Quantitativa    Área do terreno em m²                    Sim',
         ' Área privativa        Numérica    Quantitativa    Área construída em m²                    Sim',
         ' Distância ao centro   Numérica    Quantitativa    Distância ao marco em km                 Sim',
         ' Estado de             Numérica    Qualitativa     Escala de códigos alocados: 1 - Novo,    Sim',
         ' conservação                       (Códigos        0,9968 - Entre novo e regular, 0,9748 - Regular, 0,9191 - Entre',
         '                                   Alocados)       regular e reparos simples, 0,8190 - Reparos simples, 0,6680 - Reparos',
         ' Vagas de garagem      Numérica    Quantitativa    Total de vagas                           Não',
         ' Suíte                 Numérica    Dicotomica      Se há suíte. 1 - para NÃO e 2 - para SIM  Sim',
         ' Padrão construtivo -  Numérica    Proxy           CUB R-1: 2.581,39 - Baixo, 3.231,18 - Médio Sim',
         ' CUB',
         ' Valor unitário        Numérica    Dependente      Valor total / área privativa             Sim',
         '', '4)       ESTATÍSTICAS DESCRITIVAS:', '',
         ' Nome da variável                          Valor Mínimo            Valor Máximo            Amplitude           Valor Médio']
    for n, c, _ in VARS + [('Valor unitário', 'valor_unitario', '')]:
        x = u[c]
        L.append(f' {n:<40}{b(x.min()):>14}{b(x.max()):>24}{b(x.max() - x.min()):>20}{b(x.mean()):>22}')
    L += ['', '5)       COEFICIENTES DE CORRELAÇÃO, DETERMINAÇÃO E ESTATÍSTICA F:',
          f'  Coeficiente de correlação: {b(f["r"], 7)} / {b(f["r"], 7)}', f'  Coeficiente de determinação: {b(f["r2"], 7)}',
          f'  Fisher - Snedecor: {b(f["F"])}', f'  Significância do modelo (%): {b(f["sigF"] * 100)}', '',
          '6)       NORMALIDADE DOS RESÍDUOS:']
    for rot, k in (('-1σ e + 1σ', '±1'), ('-1,64σ e + 1,64σ', '±1.64'), ('-1,96σ e + 1,96σ', '±1.96')):
        L.append(f'  Resíduos situados entre {rot}          68%          {r["normalidade"][k]:.0f}%')
    L += ['', f'  Quantidade de outliers: {len(r["outliers"])}', rod,
          '9)       EQUAÇÃO DE REGRESSÃO:', '',
          '  ln (Valor unitário) = +' + b(f['b'][0], 6) + ' ... (termos omitidos no fictício)', '',
          '10)       TESTES DE HIPÓTESES (significância dos regressores):',
          '  Variáveis                                           Transf.           t Obs.             Sig.(%)']
    for (n, _, t), tt, sg in zip(VARS, f['t'][1:], f['sig'][1:]):
        L.append(f'  {n:<55}{t:>8}{b(tt):>20}{b(sg * 100):>15}')
    L.append(f'  {"Valor unitário":<55}{"ln(y)":>8}{b(f["t"][0]):>20}{b(f["sig"][0] * 100):>15}')
    L += ['', '11)      CORRELAÇÕES PARCIAIS ISOLADAS:', '', '17)      TABELA DE DADOS - AMOSTRA:', '',
          '  Variáveis Numéricas:', '',
          '  ID   Desabil       Área do       Área     Distância ao Estado de   Vagas',
          '        itado        terreno     privativa     centro    conservação']
    for i, (_, x) in enumerate(d.iterrows()):
        if i == 25:
            L.append(rod)
        L.append(f'  {x.id:<5}{"*" if x.desab else " ":<8}{b(x.area_terreno, 3):>12}{b(x.area_privativa):>13}'
                 f'{b(x.dist_centro):>12}{b(x.conservacao, 4):>12}{2:>8}')
    L += ['', '  ID   Desabil   Suíte   Padrão construtivo -   Valor', '        itado            CUB']
    for _, x in d.iterrows():
        L.append(f'  {x.id:<5}{"*" if x.desab else " ":<8}{x.suite12:>4}{b(x.cub):>22}{b(x.valor_unitario * 100):>16}')
    L += ['', '  ID   Desabil   Valor unitário']
    for _, x in d.iterrows():
        L.append(f'  {x.id:<5}{"*" if x.desab else " ":<8}{b(x.valor_unitario):>14}')
    lu, lt = ln['unitario'], ln['total']
    amp_i = (1 - lu['moda']['ic80_min'] / lu['moda']['central']) * 100
    amp_s = (lu['moda']['ic80_max'] / lu['moda']['central'] - 1) * 100
    L += [rod, '18)         ESTIMATIVAS DE VALORES:', '  Imóvel avaliando 1:',
          '     Estimativa                 Moda             Mediana                 Média               Amplitude       Grau de Precisão',
          f'     Valor Mínimo          {b(lu["moda"]["ic80_min"]):>12}{b(lu["mediana"]["ic80_min"]):>18}{b(lu["media"]["ic80_min"]):>22}{b(amp_i):>20}%',
          f'     Valor Médio           {b(lu["moda"]["central"]):>12}{b(lu["mediana"]["central"]):>18}{b(lu["media"]["central"]):>22}             -                  {r["grau_prec"]}',
          f'     Valor Máximo          {b(lu["moda"]["ic80_max"]):>12}{b(lu["mediana"]["ic80_max"]):>18}{b(lu["media"]["ic80_max"]):>22}{b(amp_s):>20}%',
          '  Dados do imóvel avaliando:', '                  Variável                      Conteúdo                      Extrapolação',
          '     Endereço                         Rua Fictícia                                  -']
    for n, c, _ in VARS:
        v = AVALIANDO[c]
        L.append(f'     {n:<38}{b(v):>16}               Não')          # 2 casas, como no relatório real
    L += ['  Valores da Moda para Nível de Confiança de 80%', '     Valor Unitário',
          f'      Minimo ({b(amp_i)}%) = {b(lu["moda"]["ic80_min"])}', f'      Médio = {b(lu["moda"]["central"])}',
          f'      Máximo ({b(amp_s)}%) = {b(lu["moda"]["ic80_max"])}', '  Valor Total',
          f'  Mínimo = {b(lt["moda"]["ic80_min"])}', f'  Médio = {b(lt["moda"]["central"])}', f'  Máximo = {b(lt["moda"]["ic80_max"])}',
          '  Intervalo Predição', f'  Mínimo = {b(lt["moda"]["predicao80_min"])}', f'  Máximo = {b(lt["moda"]["predicao80_max"])}',
          f'  Minimo (10,00%) = {b(lu["moda"]["predicao80_min"])}', f'  Máximo (10,00%) = {b(lu["moda"]["predicao80_max"])}',
          '      Campo de Arbítrio', f'      RL Mínimo = {b(lu["moda"]["central"] * .85)}', f'      RL Máximo = {b(lu["moda"]["central"] * 1.15)}', rod]
    return '\n'.join(L) + '\n'


if __name__ == '__main__':
    (AQUI / 'relatorio_sisdea_ficticio.txt').write_text(texto(dados()), encoding='utf-8')
