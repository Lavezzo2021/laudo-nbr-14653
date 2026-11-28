"""Endereço completo e fonte (9.2.1.1) e item 3 por evidência — base sintética."""
import copy
import pandas as pd, pytest
from conftest import SINT


def _df():
    d = pd.read_csv(SINT / 'amostras.csv')
    d['endereco'] = [f'Rua Fictícia {i}' for i in range(len(d))]
    d['numero'] = [str(100 + i) for i in range(len(d))]
    d['link'] = 'https://exemplo.invalid/anuncio'
    return d


@pytest.mark.parametrize('v,ok', [('123', True), ('123A', True), ('5111,', True), ('350.0', True), (350.0, True),
                                  ('0', False), ('s/n', False), ('', False), (None, False), ('Jd. Monte Rei', False),
                                  ('890 x 1142', False), (float('nan'), False)])
def test_numero_valido(m, v, ok):
    assert m._numero_valido(v) is ok


@pytest.mark.parametrize('end,num', [('Rua Valdemar Barbosa, 933', '933'), ('Av. Brasil nº 12', '12'),
                                     ('Rua X (altura 300)', None), ('Rua Sem Número', None), ('Rua 7', None),
                                     ('Av. 10 de Maio 55', None)])
def test_numero_no_endereco(m, end, num):
    assert m._numero_no_endereco(end) == num


def test_completo(m, cfg_sint):
    out = m.executar(cfg_sint, amostras=_df())
    idd = out['diagnosticos']['identificacao_dados']
    assert idd['verificavel'] and idd['atende_grau_iii'] and idd['n'] == 46
    assert not any(a['codigo'] == 'ENDERECO_INCOMPLETO' for a in out['alertas'])
    assert out['fundamentacao']['requisitos_grau_iii']['endereco_e_fonte'] is True


def test_incompleto_em_grau_iii_alerta_sem_mudar_grau(m, cfg_sint):
    d = _df(); d.loc[[0, 1], 'numero'] = ''; d.loc[2, 'link'] = ''
    out = m.executar(cfg_sint, amostras=d)
    r = m.avaliar(cfg_sint, d)
    assert out['fundamentacao']['grau'] == r['grau_fund'] == 'III'
    idd = out['diagnosticos']['identificacao_dados']
    assert idd['sem_numero'] == ['S001', 'S002'] and idd['sem_fonte'] == ['S003']
    a = [x for x in out['alertas'] if x['codigo'] == 'ENDERECO_INCOMPLETO']
    assert a and a[0]['nivel'] == 'alerta' and '2 sem número' in a[0]['mensagem']


def test_numero_dentro_do_endereco(m, cfg_sint):
    d = _df().drop(columns=['numero']); d['endereco'] = [f'Rua Fictícia, {10 + i}' for i in range(len(d))]
    out = m.executar(cfg_sint, amostras=d)
    assert out['diagnosticos']['identificacao_dados']['colunas']['numero'] == '(no endereço)'
    assert out['diagnosticos']['identificacao_dados']['atende_grau_iii']


def test_sem_coluna_de_endereco_fica_pendente(m, cfg_sint):
    out = m.executar(cfg_sint, amostras=pd.read_csv(SINT / 'amostras.csv'))
    assert out['diagnosticos']['identificacao_dados']['verificavel'] is False
    assert any(p['codigo'] == 'ENDERECO_COMPLETO_NAO_VERIFICADO' for p in out['pendencias_homologacao'])


def test_colunas_declaradas(m, cfg_sint):
    d = _df().rename(columns={'endereco': 'logr', 'numero': 'nro', 'link': 'site'})
    c = dict(cfg_sint, colunas_identificacao={'endereco': 'logr', 'numero': 'nro', 'fonte': ['site']})
    assert m.executar(c, amostras=d)['diagnosticos']['identificacao_dados']['atende_grau_iii']


@pytest.mark.parametrize('conf,foto,esperado', [(1, 1, 3), (1, None, 3), (0, None, 2), (1, 0, 2)])
def test_item3_auto(m, cfg_sint, conf, foto, esperado):
    d = _df(); d['conferido'] = conf
    if foto is not None:
        d['foto'] = foto
    d.loc[3, 'conferido'] = 0                     # dado desabilitado: não conta
    out = m.executar(dict(cfg_sint, item3_identificacao='auto'), amostras=d)
    it = out['fundamentacao']['itens']['3']
    assert it['pontos'] == esperado and it['origem'] == 'evidencia' and it['homologado'] is True


def test_item3_auto_sem_evidencia(m, cfg_sint):
    out = m.executar(dict(cfg_sint, item3_identificacao='auto'), amostras=_df())
    assert out['fundamentacao']['itens']['3'] == {'pontos': 2, 'origem': 'auto_sem_evidencia', 'homologado': False}


def test_item3_config_acima_da_evidencia(m, cfg_sint):
    d = _df(); d['conferido'] = 0
    out = m.executar(dict(cfg_sint, item3_identificacao=3), amostras=d)
    assert out['fundamentacao']['itens']['3']['pontos'] == 3                       # histórico preservado
    assert any(a['codigo'] == 'ITEM3_ACIMA_DA_EVIDENCIA' for a in out['alertas'])


def test_validacao_novos_campos(m, cfg_sint):
    with pytest.raises(m.ErroConfiguracao, match='item3_identificacao'):
        m.validar_config(dict(cfg_sint, item3_identificacao='talvez'))
    with pytest.raises(m.ErroConfiguracao, match='colunas_identificacao'):
        m.validar_config(dict(cfg_sint, colunas_identificacao={'rua': 'x'}))
    assert m.validar_config(dict(cfg_sint, item3_identificacao='auto', colunas_identificacao={'fonte': ['a', 'b']})) == []


def test_cli_texto_inalterado_com_alerta_no_stderr(tmp_path):
    import subprocess, sys
    from conftest import MOTOR
    d = _df(); d.loc[0, 'numero'] = ''
    d.to_csv(tmp_path / 'amostras.csv', index=False)
    (tmp_path / 'config.json').write_text((SINT / 'config.json').read_text(encoding='utf-8'), encoding='utf-8')
    r = subprocess.run([sys.executable, str(MOTOR), str(tmp_path / 'config.json')], capture_output=True, text=True)
    assert r.returncode == 0 and 'ALERTA: Endereço completo' in r.stderr
    assert r.stdout.startswith('MODELO:') and 'ALERTA' not in r.stdout
