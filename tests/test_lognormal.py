"""Estimativas na escala original para dependente ln(y): moda/mediana/média (base sintética)."""
import copy, math
import pandas as pd, pytest
from conftest import SINT


def test_lognormal_fatores(m, cfg_sint):
    out = m.executar(cfg_sint, amostras=pd.read_csv(SINT / 'amostras.csv'))   # config sintético usa ln(y)
    ln = out['estimativa']['lognormal']
    s2 = out['diagnosticos']['erro_padrao_regressao'] ** 2
    assert ln['s2'] == pytest.approx(s2)
    t = ln['total']
    assert t['mediana']['central'] == pytest.approx(out['estimativa']['total']['central'])
    assert t['moda']['central'] == pytest.approx(t['mediana']['central'] * math.exp(-s2))
    assert t['media']['central'] == pytest.approx(t['mediana']['central'] * math.exp(s2 / 2))
    ic = out['intervalo_confianca_80']['total']
    assert t['moda']['ic80_min'] == pytest.approx(ic['min'] * math.exp(-s2))
    assert t['moda']['predicao80_max'] == pytest.approx(out['intervalo_predicao_80']['total']['max'] * math.exp(-s2))
    assert any(p['codigo'] == 'LN_Y_MODA_X_MEDIANA' for p in out['pendencias_homologacao'])


def test_perfil_caixa_alerta_moda(m, cfg_sint):
    out = m.executar(dict(cfg_sint, perfil='caixa'), amostras=pd.read_csv(SINT / 'amostras.csv'))
    assert any(a['codigo'] == 'CAIXA_VALOR_DA_MODA' for a in out['alertas'])


def test_sem_lognormal_fora_de_ln_y(m, cfg_sint):
    c = copy.deepcopy(cfg_sint); c['dependente']['transf'] = 'y'
    out = m.executar(c, amostras=pd.read_csv(SINT / 'amostras.csv'))
    assert out['estimativa']['lognormal'] is None
