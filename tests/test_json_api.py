"""Saída JSON versionada e interface Python `executar()`."""
import json, subprocess, sys
import pandas as pd, pytest
from conftest import SINT, MOTOR

CHAVES = {'esquema', 'esquema_versao', 'motor', 'gerado_em', 'entradas', 'amostra', 'modelo', 'coeficientes', 'diagnosticos',
          'estimativa', 'intervalo_confianca_80', 'intervalo_predicao_80', 'campo_arbitrio', 'fundamentacao', 'precisao',
          'resultado_final', 'alertas', 'pendencias_homologacao'}
ESP = json.loads((SINT / 'esperado_original.json').read_text(encoding='utf-8'))


def test_executar_por_caminho(m):
    out = m.executar(SINT / 'config.json')
    assert set(out) == CHAVES
    assert out['esquema'] == 'laudo-nbr14653/resultado' and out['esquema_versao'] == '1.5'
    assert out['motor']['versao'] == m.MOTOR_VERSAO
    assert out['amostra']['n_efetiva'] == ESP['n'] and out['amostra']['n_total'] == ESP['n_total']
    assert out['amostra']['ids_desabilitados'] == ['S004', 'S018']
    assert out['estimativa']['total']['central'] == pytest.approx(ESP['total']['central'], rel=1e-12)
    assert out['intervalo_confianca_80']['unitario'] == pytest.approx({'min': ESP['unit']['ic_min'], 'max': ESP['unit']['ic_max']})
    assert out['intervalo_predicao_80']['unitario'] == pytest.approx({'min': ESP['unit']['pred_min'], 'max': ESP['unit']['pred_max']})
    assert out['fundamentacao']['grau'] == ESP['grau_fund'] and out['precisao']['grau'] == ESP['grau_prec']
    assert out['fundamentacao']['itens']['1']['origem'] == 'configuracao'
    assert out['fundamentacao']['itens']['3']['homologado'] is False
    assert out['fundamentacao']['itens']['5']['origem'] == 'calculado'
    assert len(out['coeficientes']) == ESP['k'] + 1
    assert len(out['diagnosticos']['por_dado']) == ESP['n']
    assert out['entradas']['config']['sha256'] and out['entradas']['amostras']['sha256']
    cod = {p['codigo'] for p in out['pendencias_homologacao']}
    assert {'ITEM1_DA_CONFIGURACAO', 'ITEM3_DA_CONFIGURACAO', 'CODIGOS_ALOCADOS_NAO_DECLARADOS',
            'LN_Y_MODA_X_MEDIANA', 'REQUISITOS_GRAU_III', 'PERFIL_NAO_INFORMADO'} <= cod
    json.dumps(out, allow_nan=False)   # nada de NaN/Infinity


def test_executar_com_dict_e_dataframe(m, cfg_sint):
    df = pd.read_csv(SINT / 'amostras.csv')
    out = m.executar(cfg_sint, amostras=df)
    assert out['entradas']['amostras']['resolucao'] == 'dataframe'
    assert out['estimativa']['total']['central'] == pytest.approx(ESP['total']['central'], rel=1e-12)


def test_executar_dict_com_config_path(m, cfg_sint):
    out = m.executar(cfg_sint, config_path=SINT / 'config.json')
    assert out['entradas']['amostras']['resolucao'] == 'pasta_do_config'


@pytest.mark.parametrize('perfil', ['caixa', 'reforma_tributaria', 'particular'])
def test_perfil_lista_requisitos_a_conferir(m, cfg_sint, perfil):
    out = m.executar(dict(cfg_sint, perfil=perfil), config_path=SINT / 'config.json')
    req = [p for p in out['pendencias_homologacao'] if p['codigo'] == f'PERFIL_{perfil.upper()}']
    assert req and all(p['mensagem'].startswith('A conferir') for p in req)


def test_executar_erro_e_valueerror(m, cfg_sint):
    with pytest.raises(ValueError):
        m.executar(dict(cfg_sint, amostras='nao_existe.csv'), config_path=SINT / 'config.json')


def test_item3_acima_da_evidencia(m, cfg_sint):
    df = pd.read_csv(SINT / 'amostras.csv').assign(conferido=0)
    out = m.executar(dict(cfg_sint, item3_identificacao=3), amostras=df)
    assert any(a['codigo'] == 'ITEM3_ACIMA_DA_EVIDENCIA' for a in out['alertas'])
    assert out['fundamentacao']['itens']['3']['pontos'] == 3   # enquadramento histórico preservado


def test_cli_saida_json_mantem_texto(tmp_path):
    arq = tmp_path / 'r.json'
    r = subprocess.run([sys.executable, str(MOTOR), str(SINT / 'config.json'), '--saida-json', str(arq)],
                       capture_output=True, text=True, check=True)
    assert r.stdout == (SINT / 'relatorio_esperado.txt').read_text(encoding='utf-8')
    assert json.loads(arq.read_text(encoding='utf-8'))['esquema_versao'] == '1.5'


def test_cli_opcao_desconhecida():
    r = subprocess.run([sys.executable, str(MOTOR), str(SINT / 'config.json'), '--xpto'], capture_output=True, text=True)
    assert r.returncode == 2 and 'opção desconhecida' in r.stderr
