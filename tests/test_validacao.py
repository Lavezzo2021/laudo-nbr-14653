"""Validação do esquema da configuração e das amostras."""
import copy, json
import numpy as np, pandas as pd, pytest
from conftest import SINT


def _df():
    return pd.read_csv(SINT / 'amostras.csv')


@pytest.mark.parametrize('mexe,trecho', [
    (lambda c: c.pop('amostras'), '"amostras" é obrigatório'),
    (lambda c: c['dependente'].update(transf='log(y)'), 'dependente.transf'),
    (lambda c: c['variaveis'][0].update(transf='exp(x)'), '"transf" inválida'),
    (lambda c: c['variaveis'][3].update(transf='ln(x)'), 'forma direta'),
    (lambda c: c['variaveis'][0].update(sinal_esperado='positivo'), 'sinal_esperado'),
    (lambda c: c['avaliando'].pop('area'), 'falta'),
    (lambda c: c['avaliando'].update(dist_marco='3,2'), 'número finito'),
    (lambda c: c['avaliando'].update(dist_marco=float('nan')), 'número finito'),
    (lambda c: c['avaliando'].update(dist_marco=float('inf')), 'número finito'),
    (lambda c: c['avaliando'].update(dist_marco=-1.0), 'exige valores > 0'),
    (lambda c: c['avaliando'].update(esquina=0.5), '0 ou 1'),
    (lambda c: c['avaliando'].update(area=0), 'área deve ser'),
    (lambda c: c.update(item3_identificacao=4), 'item3_identificacao'),
    (lambda c: c.update(perfil='banco'), '"perfil"'),
    (lambda c: c['variaveis'].append(dict(c['variaveis'][0])), 'repetida'),
    (lambda c: c.update(variaveis=[]), 'lista não vazia'),
])
def test_config_invalida(m, cfg_sint, mexe, trecho):
    c = copy.deepcopy(cfg_sint); mexe(c)
    with pytest.raises(m.ErroConfiguracao, match=trecho):
        m.validar_config(c)


def test_config_valida_e_chave_desconhecida_vira_aviso(m, cfg_sint):
    assert m.validar_config(cfg_sint) == []
    c = dict(cfg_sint, observacao='x')
    assert any('observacao' in a for a in m.validar_config(c))


def test_json_com_nan_rejeitado(m, tmp_path):
    p = tmp_path / 'c.json'; p.write_text('{"amostras": "a.csv", "avaliando": {"x": NaN}}', encoding='utf-8')
    with pytest.raises(m.ErroConfiguracao, match='não finito'):
        m.carrega_config(p)


def test_json_malformado(m, tmp_path):
    p = tmp_path / 'c.json'; p.write_text('{"amostras": ', encoding='utf-8')
    with pytest.raises(m.ErroConfiguracao, match='JSON inválido'):
        m.carrega_config(p)


def test_todos_os_erros_juntos(m, cfg_sint):
    c = copy.deepcopy(cfg_sint); c['dependente']['transf'] = 'z'; c['avaliando'].pop('esquina')
    with pytest.raises(m.ErroConfiguracao) as e:
        m.validar_config(c)
    assert len(e.value.erros) == 2


@pytest.mark.parametrize('mexe,trecho', [
    (lambda d: d.drop(columns=['dist_marco']), 'Colunas ausentes'),
    (lambda d: d.drop(columns=['id']), 'Colunas ausentes'),
    (lambda d: d.assign(dist_marco=d.dist_marco.where(d.index != 5, np.nan)), 'não finito'),
    (lambda d: d.assign(dist_marco=d.dist_marco.where(d.index != 5, np.inf)), 'não finito'),
    (lambda d: d.assign(dist_marco=d.dist_marco.where(d.index != 5, -2.0)), 'exige valores > 0'),
    (lambda d: d.assign(esquina=d.esquina.where(d.index != 5, 2)), '0/1'),
    (lambda d: d.assign(esquina=1), 'constante'),
    (lambda d: d.assign(habilitado=d.habilitado.where(d.index != 5, 7)), 'só 0 ou 1'),
    (lambda d: d.assign(habilitado=[1] * 5 + [0] * (len(d) - 5)), 'insuficientes'),
    (lambda d: d.assign(id='X'), 'repetidos'),
    (lambda d: d.assign(padrao=d.esquina), 'singular'),
])
def test_amostras_invalidas(m, cfg_sint, mexe, trecho):
    with pytest.raises(m.ErroAmostras, match=trecho):
        m.validar_amostras(cfg_sint, mexe(_df()))


def test_nan_em_dado_desabilitado_e_aceito(m, cfg_sint):
    d = _df(); d.loc[3, 'dist_marco'] = np.nan   # índice 3 está desabilitado
    m.validar_amostras(cfg_sint, d)
