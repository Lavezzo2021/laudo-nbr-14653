"""Saneamento assistido: sugere exclusões (|z| > 2, um dado por vez, até 2 rodadas) sem alterar nada. Base sintética."""
import json, subprocess, sys
import pandas as pd, pytest
from conftest import SINT, MOTOR


def _df(outliers=()):
    d = pd.read_csv(SINT / 'amostras.csv')
    for i, f in outliers:
        d.loc[d.id == i, 'valor_unitario'] *= f
    return d


def test_sem_outlier_relevante_nada_a_sugerir(m, cfg_sint):
    sn = m.saneamento(cfg_sint, _df(), limite=10)                 # nenhum resíduo acima do limite
    assert sn['passos'] == [] and sn['excluidos_sugeridos'] == [] and sn['aplicado'] is False


def test_um_dado_por_vez_maximo_duas_rodadas(m, cfg_sint):
    d = _df([('S010', 1.6), ('S020', 0.6), ('S030', 1.5)])
    antes = d.copy()
    sn = m.saneamento(cfg_sint, d)
    assert len(sn['passos']) == 2                                   # nunca mais que 2 rodadas
    assert [p['rodada'] for p in sn['passos']] == [1, 2]
    assert len(set(sn['excluidos_sugeridos'])) == 2
    p1 = sn['passos'][0]
    assert abs(p1['residuo_padronizado']) > 2 and p1['depois']['n'] == p1['antes']['n'] - 1
    assert sn['final']['n'] == sn['original']['n'] - 2
    pd.testing.assert_frame_equal(d, antes)                         # a base não foi alterada


def test_maior_residuo_primeiro(m, cfg_sint):
    d = _df([('S010', 1.9), ('S020', 1.3)])
    r = m.avaliar(cfg_sint, d)
    import numpy as np
    esperado = str(r['df']['id'].iloc[int(np.argmax(np.abs(r['z'])))])
    assert m.saneamento(cfg_sint, d)['passos'][0]['id'] == esperado == 'S010'


def test_valor_com_e_sem_o_dado(m, cfg_sint):
    d = _df([('S010', 1.8)])
    sn = m.saneamento(cfg_sint, d)
    p = sn['passos'][0]
    x = d.copy(); x.loc[x.id == p['id'], 'habilitado'] = 0
    assert p['depois']['valor_total_central'] == pytest.approx(m.avaliar(cfg_sint, x)['total']['central'])
    assert p['variacao_valor_pct'] == pytest.approx((p['depois']['valor_total_central'] / p['antes']['valor_total_central'] - 1) * 100)
    assert {i['id'] for i in sn['influencia_outliers_originais']} >= {'S010'}


def test_sobe_grau_e_aviso(m, cfg_sint, monkeypatch):
    """Se a exclusão sugerida sobe o grau, o passo é marcado e sai o aviso da regra 8."""
    d = _df([('S010', 1.8)])
    real = m.avaliar
    def avaliar_fake(cfg, df):
        r = real(cfg, df)
        if (pd.to_numeric(df['habilitado']) == 0).sum() > 2:       # depois da 1ª exclusão sugerida
            r = dict(r, grau_prec='III', grau_fund='III')
        else:
            r = dict(r, grau_fund='II')
        return r
    monkeypatch.setattr(m, 'avaliar', avaliar_fake)
    sn = m.saneamento(cfg_sint, d)
    assert sn['passos'][0]['sobe_grau'] is True
    assert any('SOBE o grau' in a for a in sn['avisos'])


def test_interrompe_se_inviabilizar_modelo(m, cfg_sint):
    d = _df([('S010', 2.5)])
    d['habilitado'] = 0; d.loc[d.index[:6], 'habilitado'] = 1; d.loc[d.id == 'S010', 'habilitado'] = 1
    sn = m.saneamento(cfg_sint, d)
    assert not sn['passos'] or sn['passos'][0].get('interrompido') or sn['passos'][0]['depois']['n'] >= 6


def test_executar_json_e_cli(m, cfg_sint, tmp_path):
    d = _df([('S010', 1.8)])
    out = m.executar(cfg_sint, amostras=d, sanear=True)
    json.dumps(out['saneamento'], allow_nan=False)
    assert out['esquema_versao'] == '1.5' and 'saneamento' in out
    assert 'saneamento' not in m.executar(cfg_sint, amostras=d)
    d.to_csv(tmp_path / 'amostras.csv', index=False)
    (tmp_path / 'config.json').write_text((SINT / 'config.json').read_text(encoding='utf-8'), encoding='utf-8')
    r = subprocess.run([sys.executable, str(MOTOR), str(tmp_path / 'config.json'), '--saneamento'], capture_output=True, text=True)
    assert r.returncode == 0 and 'SANEAMENTO ASSISTIDO' in r.stdout and 'Rodada 1: dado S010' in r.stdout
    r2 = subprocess.run([sys.executable, str(MOTOR), str(tmp_path / 'config.json')], capture_output=True, text=True)
    assert 'SANEAMENTO' not in r2.stdout
