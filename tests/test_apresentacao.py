"""Arredondamento, valor por extenso e equação na forma não transformada."""
import math, sys
import pandas as pd, pytest
from conftest import RAIZ, SINT

sys.path.insert(0, str(RAIZ / '01_Motor'))
import apresentacao as ap  # noqa: E402


@pytest.mark.parametrize('v,esp', [(720018.63, 720000), (630384.75, 630000), (7811075.53, 7810000), (387956.18, 388000),
                                   (47357.19, 47400), (999.6, 1000), (100.49, 100), (1234567890.0, 1230000000), (8.236, 8.24)])
def test_arredonda_3_significativos(v, esp):
    a = ap.arredonda(v)
    assert a['arredondado'] == pytest.approx(esp) and a['dentro_do_limite'] and abs(a['diferenca_pct']) <= 0.5 + 1e-9


def test_arredonda_invalido():
    for v in (0, -1, float('nan'), None):
        with pytest.raises(ValueError):
            ap.arredonda(v)


@pytest.mark.parametrize('n,txt', [
    (1, 'um'), (10, 'dez'), (15, 'quinze'), (21, 'vinte e um'), (100, 'cem'), (101, 'cento e um'), (110, 'cento e dez'),
    (999, 'novecentos e noventa e nove'), (1000, 'mil'), (1001, 'mil e um'), (1100, 'mil e cem'), (1200, 'mil e duzentos'),
    (1250, 'mil, duzentos e cinquenta'), (2000, 'dois mil'), (21000, 'vinte e um mil'), (100000, 'cem mil'),
    (720000, 'setecentos e vinte mil'), (388000, 'trezentos e oitenta e oito mil'), (1000000, 'um milhão'),
    (2000000, 'dois milhões'), (1000001, 'um milhão e um'), (7810000, 'sete milhões, oitocentos e dez mil'),
    (1500000, 'um milhão e quinhentos mil'), (2001000, 'dois milhões e mil'), (1000000000, 'um bilhão')])
def test_inteiro_extenso(n, txt):
    assert ap.inteiro_extenso(n) == txt


@pytest.mark.parametrize('v,txt', [
    (720000, 'setecentos e vinte mil reais'), (7810000, 'sete milhões, oitocentos e dez mil reais'),
    (7000000, 'sete milhões de reais'), (1000000, 'um milhão de reais'), (1, 'um real'), (0.01, 'um centavo'),
    (1.5, 'um real e cinquenta centavos'), (210660.34, 'duzentos e dez mil, seiscentos e sessenta reais e trinta e quatro centavos'),
    (0, 'zero real')])
def test_reais_extenso(v, txt):
    assert ap.reais_extenso(v) == txt


def _avalia(cfg, b, x):
    """Valor pela forma transformada (referência), para conferir a não transformada."""
    sys.path.insert(0, str(RAIZ / '01_Motor'))
    import motor_nbr14653 as m
    z = b[0] + sum(bj * m.T[v['transf']][0](x[v['coluna']]) for bj, v in zip(b[1:], cfg['variaveis']))
    return m.TY[cfg['dependente']['transf']][1](z)


def test_equacao_ln_y_produto(m, cfg_sint):
    r = m.avaliar(cfg_sint, pd.read_csv(SINT / 'amostras.csv'))
    b = [float(x) for x in r['fit']['b']]
    eq = ap.equacao_nao_transformada(cfg_sint, b)
    assert eq['forma'] == 'produto'
    assert eq['texto'].startswith(f"Valor unitário = {ap.fmt_br(math.exp(b[0]), 2)} · Distância ao marco^−")
    assert 'e^(' in eq['texto'] and 'Esquina' in eq['texto']
    # conferência numérica: produto dos fatores = g⁻¹(ẑ)
    x = cfg_sint['avaliando']
    prod = math.exp(b[0]) * x['dist_marco'] ** b[1] * x['area'] ** b[2] * math.exp(b[3] * x['padrao']) * math.exp(b[4] * x['esquina'])
    assert prod == pytest.approx(_avalia(cfg_sint, b, x)) == pytest.approx(r['unit']['central'])


@pytest.mark.parametrize('tr,forma,inicio', [('y', 'direta', 'Valor unitário = '), ('1/y', 'inversa', 'Valor unitário = 1 / ('),
                                             ('y²', 'inversa', 'Valor unitário = √('), ('√y', 'inversa', 'Valor unitário = ('),
                                             ('1/√y', 'inversa', 'Valor unitário = 1 / (')])
def test_equacao_demais_transformacoes(cfg_sint, tr, forma, inicio):
    c = dict(cfg_sint, dependente=dict(cfg_sint['dependente'], transf=tr))
    eq = ap.equacao_nao_transformada(c, [1.5, -0.2, 0.3, 0.4, 0.05])
    assert eq['forma'] == forma and eq['texto'].startswith(inicio)


def test_resultado_final_no_json(m, cfg_sint):
    df = pd.read_csv(SINT / 'amostras.csv')
    out = m.executar(cfg_sint, amostras=df)
    rf = out['resultado_final']
    assert rf['valor_calculado'] == pytest.approx(out['estimativa']['total']['central'])
    assert rf['valor_arredondado'] == ap.arredonda(rf['valor_calculado'])['arredondado']
    assert rf['extenso'] == ap.reais_extenso(rf['valor_arredondado']) and rf['texto'].startswith('R$ ')
    assert 'mediana' in rf['base']                                   # ln(y) fora da Caixa: pendente
    caixa = m.executar(dict(cfg_sint, perfil='caixa'), amostras=df)['resultado_final']
    assert 'moda' in caixa['base']
    assert caixa['valor_calculado'] == pytest.approx(out['estimativa']['lognormal']['total']['moda']['central'])
    assert out['modelo']['equacao_nao_transformada']['forma'] == 'produto'
    assert any(p['codigo'] == 'ARREDONDAMENTO_A_CONFERIR' for p in out['pendencias_homologacao'])


def test_cli_final(tmp_path):
    import subprocess
    from conftest import MOTOR
    r = subprocess.run([sys.executable, str(MOTOR), str(SINT / 'config.json'), '--final'], capture_output=True, text=True)
    assert r.returncode == 0 and 'RESULTADO FINAL' in r.stdout and 'reais' in r.stdout and 'Equação (forma não transformada' in r.stdout
    r2 = subprocess.run([sys.executable, str(MOTOR), str(SINT / 'config.json')], capture_output=True, text=True)
    assert r2.stdout == (SINT / 'relatorio_esperado.txt').read_text(encoding='utf-8')
