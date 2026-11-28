"""Regressão sobre base SINTÉTICA: o motor 1.1.0 deve reproduzir exatamente o motor original 1.0.0."""
import json, subprocess, sys
import numpy as np, pandas as pd, pytest
from conftest import SINT, MOTOR, RAIZ

ESP = json.loads((SINT / 'esperado_original.json').read_text(encoding='utf-8'))


def test_base_sintetica_e_deterministica():
    sys.path.insert(0, str(SINT))
    import gera
    atual = pd.read_csv(SINT / 'amostras.csv')
    pd.testing.assert_frame_equal(gera.gera(), atual, check_dtype=False)


def test_resultados_iguais_ao_motor_original(m, cfg_sint):
    r = m.avaliar(cfg_sint, pd.read_csv(SINT / 'amostras.csv'))
    f = r['fit']
    assert (r['n_total'], r['n'], r['k']) == (ESP['n_total'], ESP['n'], ESP['k'])
    np.testing.assert_allclose(f['b'], ESP['b'], rtol=1e-12)
    np.testing.assert_allclose(f['se'], ESP['se'], rtol=1e-12)
    for k in ('r2', 'r2a', 'F', 's'):
        assert f[k] == pytest.approx(ESP[k], rel=1e-12)
    for k, v in ESP['unit'].items():
        assert r['unit'][k] == pytest.approx(v, rel=1e-12)
    for k, v in ESP['total'].items():
        assert r['total'][k] == pytest.approx(v, rel=1e-12)
    assert r['amplitude_pct'] == pytest.approx(ESP['amplitude_pct'], rel=1e-12)
    assert {str(k): v for k, v in r['pontos'].items()} == ESP['pontos']
    assert (r['pontos_total'], r['grau_fund'], r['grau_prec']) == (ESP['pontos_total'], ESP['grau_fund'], ESP['grau_prec'])
    assert r['outliers'] == ESP['outliers']


def test_mqo_confere_com_lstsq(m, cfg_sint):
    df = pd.read_csv(SINT / 'amostras.csv'); df = df[df.habilitado == 1].reset_index(drop=True)
    X = m.monta_X(df, cfg_sint['variaveis']); y = np.log(df.valor_unitario.values)
    b_ref = np.linalg.lstsq(X, y, rcond=None)[0]
    np.testing.assert_allclose(m.ols(X, y)['b'], b_ref, rtol=1e-9)


def test_relatorio_texto_inalterado():
    """A saída textual do CLI continua idêntica à do motor original (executando de outro diretório)."""
    out = subprocess.run([sys.executable, str(MOTOR), str(SINT / 'config.json')], capture_output=True, text=True,
                         cwd='/', check=True).stdout
    assert out == (SINT / 'relatorio_esperado.txt').read_text(encoding='utf-8')
