"""Micronumerosidade (Anexo A): limites, dicotômicas, códigos alocados e alertas. Base sintética."""
import copy
import pandas as pd, pytest
from conftest import SINT


def _df():
    return pd.read_csv(SINT / 'amostras.csv')


@pytest.mark.parametrize('n,lim', [(10, 3), (30, 3), (31, 3.1), (46, 4.6), (100, 10), (101, 10), (500, 10)])
def test_limites(m, n, lim):
    assert m.limite_micronumerosidade(n)[0] == pytest.approx(lim)


def test_sintetico_atende(m, cfg_sint):
    out = m.executar(cfg_sint, amostras=_df())
    mic = out['diagnosticos']['micronumerosidade']
    assert mic['atende'] and mic['n'] == 46 and mic['n_minimo_geral'] == 15
    assert [c['valor'] for c in mic['variaveis'][0]['classes']] == [0, 1]
    assert not any(a['codigo'] == 'MICRONUMEROSIDADE_NAO_ATENDIDA' for a in out['alertas'])
    assert out['fundamentacao']['micronumerosidade'] == {'atende': True, 'considerada_no_grau': False}


def test_dicotomica_com_classe_pequena_gera_alerta_sem_mudar_grau(m, cfg_sint):
    base = m.executar(cfg_sint, amostras=_df())
    d = _df(); d['esquina'] = 0; d.loc[[0, 1, 2, 5], 'esquina'] = 1   # 4 dados na classe 1 (< 4,6)
    out = m.executar(cfg_sint, amostras=d)
    mic = out['diagnosticos']['micronumerosidade']
    assert not mic['atende']
    cls = {c['valor']: c for c in mic['variaveis'][0]['classes']}
    assert cls[1]['n'] == 4 and not cls[1]['atende'] and cls[0]['atende']
    al = [a for a in out['alertas'] if a['codigo'] == 'MICRONUMEROSIDADE_NAO_ATENDIDA']
    assert al and 'Esquina = 1: 4 dado(s)' in al[0]['mensagem']
    assert any(p['codigo'] == 'MICRONUMEROSIDADE_EFEITO_NO_GRAU' for p in out['pendencias_homologacao'])
    # enquadramento calculado do mesmo jeito que antes (regra só alerta)
    r = m.avaliar(cfg_sint, d)
    assert out['fundamentacao']['grau'] == r['grau_fund'] and out['fundamentacao']['pontos_total'] == r['pontos_total']
    assert base['fundamentacao']['micronumerosidade']['atende']


def test_codigo_alocado(m, cfg_sint):
    c = copy.deepcopy(cfg_sint); c['variaveis'][2]['codigo_alocado'] = True
    out = m.executar(c, amostras=_df())
    v = [x for x in out['diagnosticos']['micronumerosidade']['variaveis'] if x['coluna'] == 'padrao'][0]
    assert v['tipo'] == 'codigo_alocado' and [cl['valor'] for cl in v['classes']] == [1, 2, 3]
    assert sum(cl['n'] for cl in v['classes']) == 46
    assert not any(p['codigo'] == 'CODIGOS_ALOCADOS_NAO_DECLARADOS' for p in out['pendencias_homologacao'])


def test_codigo_alocado_com_classe_pequena(m, cfg_sint):
    c = copy.deepcopy(cfg_sint); c['variaveis'][2]['codigo_alocado'] = True
    d = _df(); d.loc[d.padrao == 3, 'padrao'] = 2; d.loc[[0, 1], 'padrao'] = 3   # código 3 com 2 dados
    out = m.executar(c, amostras=d)
    assert any(a['codigo'] == 'MICRONUMEROSIDADE_NAO_ATENDIDA' and 'Padrão (código) = 3: 2 dado(s)' in a['mensagem']
               for a in out['alertas'])


def test_codigo_do_avaliando_fora_da_amostra(m, cfg_sint):
    c = copy.deepcopy(cfg_sint); c['variaveis'][2]['codigo_alocado'] = True; c['avaliando']['padrao'] = 4
    out = m.executar(c, amostras=_df())
    assert any(a['codigo'] == 'CODIGO_FORA_DA_AMOSTRA' for a in out['alertas'])


def test_validacao_codigo_alocado(m, cfg_sint):
    c = copy.deepcopy(cfg_sint); c['variaveis'][3]['codigo_alocado'] = True
    with pytest.raises(m.ErroConfiguracao, match='dicotômica e código alocado'):
        m.validar_config(c)
    c = copy.deepcopy(cfg_sint); c['variaveis'][2]['codigo_alocado'] = True; c['avaliando']['padrao'] = 2.5
    with pytest.raises(m.ErroConfiguracao, match='inteiro'):
        m.validar_config(c)
    c = copy.deepcopy(cfg_sint); c['variaveis'][2]['codigo_alocado'] = True
    d = _df().astype({'padrao': float}); d.loc[0, 'padrao'] = 1.5
    with pytest.raises(m.ErroAmostras, match='inteiro'):
        m.validar_amostras(c, d)


def test_cli_alerta_no_stderr_texto_inalterado(tmp_path):
    import json, subprocess, sys
    from conftest import MOTOR
    d = _df(); d['esquina'] = 0; d.loc[[0, 1, 2, 5], 'esquina'] = 1
    d.to_csv(tmp_path / 'amostras.csv', index=False)
    (tmp_path / 'config.json').write_text((SINT / 'config.json').read_text(encoding='utf-8'), encoding='utf-8')
    r = subprocess.run([sys.executable, str(MOTOR), str(tmp_path / 'config.json')], capture_output=True, text=True)
    assert r.returncode == 0 and 'ALERTA:' in r.stderr and 'micronumerosidade' in r.stderr
    assert 'ALERTA' not in r.stdout
