"""Importador de relatórios SisDEA — testado com relatório FICTÍCIO (tests/sintetico/gera_relatorio_sisdea.py)."""
import json, math, sys
import pandas as pd, pytest
from conftest import RAIZ, SINT

sys.path.insert(0, str(RAIZ / '01_Motor'))
import importa_sisdea as I  # noqa: E402

TXT = (SINT / 'relatorio_sisdea_ficticio.txt').read_text(encoding='utf-8')


@pytest.fixture
def importado(tmp_path):
    cfg, esp = I.importa_texto(TXT, tmp_path, 'ficticio')
    return tmp_path, cfg, esp


def test_relatorio_ficticio_e_deterministico():
    sys.path.insert(0, str(SINT))
    import gera_relatorio_sisdea as g
    assert g.texto(g.dados()) == TXT


def test_config_importada(importado):
    _, cfg, esp = importado
    assert cfg['dependente']['transf'] == 'ln(y)' and cfg['dependente']['unitario'] is True
    assert [v['transf'] for v in cfg['variaveis']] == ['ln(x)', 'ln(x)', 'x', 'x', 'x', 'x']
    suite = [v for v in cfg['variaveis'] if v['nome'] == 'Suíte'][0]
    assert suite.get('dicotomica') is True
    assert esp['classificacao']['Estado de conservação'] == 'codigo_alocado'     # nome quebrado em 2 linhas
    assert esp['classificacao']['Padrão construtivo - CUB'] == 'quantitativa'    # Proxy
    assert cfg['perfil'] == 'caixa'


def test_amostras_importadas(importado):
    pasta, cfg, _ = importado
    df = pd.read_csv(pasta / 'amostras.csv')
    assert len(df) == 40 and df.habilitado.sum() == 38                 # dois desabilitados (*)
    assert set(df.suite) == {0, 1}                                       # 1/2 -> 0/1
    assert df.loc[df.id == 26, 'area_do_terreno'].notna().all()        # linha depois da quebra de página


def test_avaliando_codigo_exato_e_area(importado):
    _, cfg, esp = importado
    av = cfg['avaliando']
    assert av['estado_de_conservacao'] == 0.9191                         # exibido 0,92 no relatório
    assert av['suite'] == 1                                              # 2 (SisDEA) -> 1
    assert av['area_unitario'] == pytest.approx(120.0, abs=0.01)         # total ÷ unitário
    assert any('código exato' in a for a in esp['avisos'])


def test_estimativas_lidas(importado):
    _, _, esp = importado
    e = esp['estimativas']
    assert e['oficial'] == 'moda' and e['colunas'] == ['moda', 'mediana', 'média']
    assert e['moda']['med'] < e['mediana']['med'] < e['média']['med']
    assert e['unitario']['med'] == e['moda']['med']


def test_conferencia_motor_igual_ao_relatorio(importado):
    pasta, _, esp = importado
    r = I.conferir(pasta)
    assert r['n'][0] == r['n'][1] == 38
    assert r['r2'][1] == pytest.approx(r['r2'][0], abs=1e-7)
    assert abs(r['dif_moda_lognormal_pct']) < 0.005                      # moda = exp(ẑ − s²)
    assert r['grau_precisao'][0] == r['grau_precisao'][1]


def test_secao_ausente_da_erro_claro(tmp_path):
    with pytest.raises(I.ErroImportacao, match='TESTES DE HIP'):
        I.importa_texto(TXT.replace('TESTES DE HIPÓTESES', 'XXX'), tmp_path)


@pytest.mark.parametrize('s,v', [('3.231,18', 3231.18), ('-1,43712776E-05', -1.43712776e-05), ('20.260.824', 20260824.0),
                                 ('0,6680', 0.668), ('12,41%', 12.41)])
def test_numeros_brasileiros(s, v):
    assert I.br(s) == pytest.approx(v)


def test_texto_limpo_troca_tracos_unicode():
    assert I.limpa_texto('a ‐ b − c') == 'a - b - c'
