"""
Apresentação do resultado no laudo: arredondamento, valor por extenso e equação na forma não transformada.
Não faz cálculo de avaliação (isso é do motor_nbr14653.py); só formata o que o motor calculou.
"""
import math

ARREDONDAMENTO_REGRA = ('3 algarismos significativos (prática dos laudos do projeto), conferindo o limite de 1% '
                        'sobre o valor central (NBR 14653-1:2019 — a conferir)')


# ---------------------------------------------------------------- números
def fmt_br(v, d=2):
    s = f'{v:,.{d}f}'
    return s.replace(',', 'X').replace('.', ',').replace('X', '.')


def arredonda(valor, algarismos=3, limite_pct=1.0):
    """Arredonda para `algarismos` significativos e confere a diferença contra o limite (%).
    Ex.: 720.018,63 -> 720.000; 7.811.075,53 -> 7.810.000; 387.956,18 -> 388.000."""
    if valor is None or not math.isfinite(valor) or valor <= 0:
        raise ValueError(f'Valor inválido para arredondar: {valor!r}')
    casa = algarismos - int(math.floor(math.log10(valor))) - 1
    arr = round(valor, casa)
    if casa <= 0:
        arr = float(int(round(arr)))
    dif = (arr / valor - 1) * 100
    return {'valor': float(valor), 'arredondado': float(arr), 'diferenca_pct': float(dif), 'dentro_do_limite': bool(abs(dif) <= limite_pct + 1e-12),
            'limite_pct': limite_pct, 'regra': ARREDONDAMENTO_REGRA}


# ---------------------------------------------------------------- por extenso (pt-BR)
_UNI = ['zero', 'um', 'dois', 'três', 'quatro', 'cinco', 'seis', 'sete', 'oito', 'nove', 'dez', 'onze', 'doze', 'treze',
        'quatorze', 'quinze', 'dezesseis', 'dezessete', 'dezoito', 'dezenove']
_DEZ = ['', '', 'vinte', 'trinta', 'quarenta', 'cinquenta', 'sessenta', 'setenta', 'oitenta', 'noventa']
_CEN = ['', 'cento', 'duzentos', 'trezentos', 'quatrocentos', 'quinhentos', 'seiscentos', 'setecentos', 'oitocentos',
        'novecentos']
_ESCALAS = [('', ''), ('mil', 'mil'), ('milhão', 'milhões'), ('bilhão', 'bilhões'), ('trilhão', 'trilhões')]


def _ate_999(n):
    if n == 0:
        return ''
    if n == 100:
        return 'cem'
    c, r = divmod(n, 100)
    partes = []
    if c:
        partes.append(_CEN[c])
    if r:
        if r < 20:
            partes.append(_UNI[r])
        else:
            d, u = divmod(r, 10)
            partes.append(_DEZ[d] + (f' e {_UNI[u]}' if u else ''))
    return ' e '.join(partes)


def inteiro_extenso(n):
    """Número inteiro por extenso: 7810000 -> 'sete milhões, oitocentos e dez mil'."""
    n = int(n)
    if n < 0:
        raise ValueError('Número negativo.')
    if n == 0:
        return 'zero'
    grupos = []
    i = 0
    while n:
        n, g = divmod(n, 1000)
        grupos.append((i, g)); i += 1
    if i > len(_ESCALAS):
        raise ValueError('Número grande demais.')
    termos = []
    for esc, g in reversed(grupos):
        if not g:
            continue
        sing, plur = _ESCALAS[esc]
        if esc == 1:
            txt = 'mil' if g == 1 else f'{_ate_999(g)} mil'
        elif esc == 0:
            txt = _ate_999(g)
        else:
            txt = f'{_ate_999(g)} {sing if g == 1 else plur}'
        termos.append((g, txt))
    if len(termos) == 1:
        return termos[0][1]
    ult_g, ult_txt = termos[-1]
    ligacao = ' e ' if (ult_g < 100 or ult_g % 100 == 0) else ', '
    return ', '.join(t for _, t in termos[:-1]) + ligacao + ult_txt


def reais_extenso(valor):
    """Valor em reais por extenso: 720000 -> 'setecentos e vinte mil reais'; 7000000 -> 'sete milhões de reais'."""
    if valor is None or not math.isfinite(valor) or valor < 0:
        raise ValueError(f'Valor inválido: {valor!r}')
    centavos_tot = int(round(valor * 100))
    inteiro, cent = divmod(centavos_tot, 100)
    partes = []
    if inteiro:
        txt = inteiro_extenso(inteiro)
        exato_milhao = inteiro >= 1_000_000 and inteiro % 1_000_000 == 0
        partes.append(txt + (' de reais' if exato_milhao else ' real' if inteiro == 1 else ' reais'))
    if cent:
        partes.append(inteiro_extenso(cent) + (' centavo' if cent == 1 else ' centavos'))
    return ' e '.join(partes) if partes else 'zero real'


# ---------------------------------------------------------------- equação na forma não transformada (A.9)
def _num(v, d=6):
    s = fmt_br(abs(v), d) if abs(v) >= 1e-4 or v == 0 else f'{abs(v):.6E}'.replace('.', ',')
    return ('−' if v < 0 else '') + s


def _fator_exp(b, termo):
    """exp(b·termo) escrito como potência de e."""
    return f'e^({_num(b)} · {termo})'


def equacao_nao_transformada(cfg, b):
    """Escreve a equação com a variável dependente na forma não transformada (A.9).
    Para ln(y): produto de fatores (x^b para ln(x); e^(b·g(x)) para as demais). Para as outras transformações:
    y = g⁻¹(b0 + Σ b·g(x)). Devolve dict com 'texto' e 'forma'."""
    nome = cfg['dependente']['nome']
    ty = cfg['dependente']['transf']
    termos_lin = []
    for j, v in enumerate(cfg['variaveis']):
        t = v['transf'].replace('x', v['nome'])
        termos_lin.append((b[j + 1], t, v))
    if ty == 'ln(y)':
        fatores = [fmt_br(math.exp(b[0]), 2)]
        for bj, t, v in termos_lin:
            if v['transf'] == 'ln(x)':
                fatores.append(f"{v['nome']}^{_num(bj)}")
            else:
                fatores.append(_fator_exp(bj, t))
        return {'forma': 'produto', 'texto': f'{nome} = ' + ' · '.join(fatores)}
    soma = _num(b[0], 10 if abs(b[0]) < 1 else 6)
    for bj, t, _ in termos_lin:
        soma += f" {'+' if bj >= 0 else '−'} {_num(abs(bj), 10 if abs(bj) < 1 else 6)} · {t}"
    inv = {'y': '{s}', '1/y': '1 / ({s})', 'y²': '√({s})', '√y': '({s})²', '1/y²': '1 / √({s})', '1/√y': '1 / ({s})²'}[ty]
    return {'forma': 'inversa' if ty != 'y' else 'direta', 'texto': f'{nome} = ' + inv.format(s=soma)}
