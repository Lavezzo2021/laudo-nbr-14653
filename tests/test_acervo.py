"""Regressão sobre o ACERVO REAL (6 casos do handoff §5.5). Os dados reais e os valores esperados ficam fora do
versionamento (02_Configs/, 03_Amostras/, Laudos/, tests/acervo/); sem eles, estes testes são pulados."""
import json
import pytest
from conftest import RAIZ, ACERVO

BASE, HAND = ACERVO / 'esperados_baseline.json', ACERVO / 'referencias_handoff.json'
pytestmark = pytest.mark.skipif(not (BASE.exists() and HAND.exists()), reason='acervo real ausente (não versionado)')
CASOS = list(json.loads(BASE.read_text(encoding='utf-8'))['casos']) if BASE.exists() else []


def _roda(m, nome):
    b = json.loads(BASE.read_text(encoding='utf-8'))['casos'][nome]
    cfg_path = RAIZ / b['config']
    if not cfg_path.exists():
        pytest.skip(f'config ausente: {cfg_path.name}')
    return b, m.executar(cfg_path)


@pytest.mark.parametrize('nome', CASOS)
def test_igual_ao_motor_original(m, nome):
    """Linha de base gravada com o motor 1.0.0 sem alterações: tudo deve bater (tolerância numérica 1e-9)."""
    b, out = _roda(m, nome)
    assert out['amostra']['n_efetiva'] == b['n'] and out['amostra']['n_total'] == b['n_total']
    assert out['diagnosticos']['r2'] == pytest.approx(b['r2'], rel=1e-9)
    assert out['diagnosticos']['F'] == pytest.approx(b['F'], rel=1e-9)
    assert out['estimativa']['unitario']['central'] == pytest.approx(b['unit']['central'], rel=1e-9)
    assert out['estimativa']['total']['central'] == pytest.approx(b['total']['central'], rel=1e-9)
    assert out['intervalo_confianca_80']['total'] == pytest.approx({'min': b['total']['ic_min'], 'max': b['total']['ic_max']}, rel=1e-9)
    assert out['intervalo_predicao_80']['unitario'] == pytest.approx({'min': b['unit']['pred_min'], 'max': b['unit']['pred_max']}, rel=1e-9)
    assert out['intervalo_confianca_80']['amplitude_pct'] == pytest.approx(b['amplitude_pct'], rel=1e-9)
    assert {k: v['pontos'] for k, v in out['fundamentacao']['itens'].items()} == b['pontos']
    assert (out['fundamentacao']['grau'], out['precisao']['grau']) == (b['grau_fund'], b['grau_prec'])


@pytest.mark.parametrize('nome', CASOS)
def test_confere_com_handoff(m, nome):
    """Valores declarados no handoff (arredondados como lá)."""
    h = json.loads(HAND.read_text(encoding='utf-8'))['casos'][nome]
    _, out = _roda(m, nome)
    d, e, ic = out['diagnosticos'], out['estimativa'], out['intervalo_confianca_80']
    if 'n' in h: assert out['amostra']['n_efetiva'] == h['n']
    if 'n_total' in h: assert out['amostra']['n_total'] == h['n_total']
    if 'r2' in h: assert round(d['r2'], len(str(h['r2']).split('.')[1])) == h['r2']
    if 'F' in h: assert round(d['F'], 2) == h['F']
    if 'sigF_pct' in h: assert round(d['significancia_F_pct'], 2) == h['sigF_pct']
    if 'unit_central' in h: assert round(e['unitario']['central'], 2) == h['unit_central']
    assert round(e['total']['central'], 2) == h['total_central']
    if 'total_ic' in h: assert [round(ic['total']['min'], 2), round(ic['total']['max'], 2)] == h['total_ic']
    if 'amplitude_pct' in h: assert round(ic['amplitude_pct'], 2) == h['amplitude_pct']
    if 'pontos' in h: assert {k: v['pontos'] for k, v in out['fundamentacao']['itens'].items()} == h['pontos']
    if 'pontos_total' in h: assert out['fundamentacao']['pontos_total'] == h['pontos_total']
    if 'item5' in h: assert out['fundamentacao']['itens']['5']['pontos'] == h['item5']
    if 'sig_max_pct' in h: assert round(max(c['significancia_pct'] for c in out['coeficientes'][1:]), 2) == h['sig_max_pct']
    if 'grau_fund' in h: assert out['fundamentacao']['grau'] == h['grau_fund']
    if 'grau_prec' in h: assert out['precisao']['grau'] == h['grau_prec']


def _hand():
    return json.loads(HAND.read_text(encoding='utf-8'))['casos'] if HAND.exists() else {}


@pytest.mark.parametrize('nome', [n for n, h in _hand().items() if 'sisdea_total' in h])
def test_diferenca_conhecida_sisdea(m, nome):
    """Diferença registrada em relação ao SisDEA (bug 15): o motor adota g⁻¹(ẑ); o SisDEA, a moda."""
    h = _hand()[nome]
    _, out = _roda(m, nome)
    dif = abs(out['estimativa']['total']['central'] / h['sisdea_total'] - 1) * 100
    assert dif <= h['sisdea_limite_pct'] + 1e-3


@pytest.mark.parametrize('nome', [n for n, h in _hand().items() if 'alertas_esperados' in h])
def test_alertas_esperados(m, nome):
    """Alertas conhecidos do acervo (ex.: ŷ fora do domínio da inversa) devem aparecer, não virar NaN silencioso."""
    _, out = _roda(m, nome)
    assert set(_hand()[nome]['alertas_esperados']) <= {a['codigo'] for a in out['alertas']}


@pytest.mark.parametrize('nome', [n for n, h in _hand().items() if 'micronumerosidade_atende' in h])
def test_micronumerosidade_acervo(m, nome):
    """Anexo A nos casos reais. O enquadramento histórico deve continuar igual (a regra só gera alerta)."""
    h = _hand()[nome]
    b, out = _roda(m, nome)
    assert out['diagnosticos']['micronumerosidade']['atende'] is h['micronumerosidade_atende']
    assert out['fundamentacao']['grau'] == b['grau_fund']


@pytest.mark.parametrize('nome', [n for n, h in _hand().items() if 'endereco_atende' in h])
def test_endereco_completo_acervo(m, nome):
    """9.2.1.1: endereço completo e fonte nos casos reais; o enquadramento histórico não muda."""
    b, out = _roda(m, nome)
    assert out['diagnosticos']['identificacao_dados']['atende_grau_iii'] is _hand()[nome]['endereco_atende']
    assert out['fundamentacao']['grau'] == b['grau_fund']


@pytest.mark.parametrize('nome', [n for n, h in _hand().items() if 'valor_final' in h])
def test_valor_final_arredondado(m, nome):
    """Valor final dos laudos (handoff Anexo A / §2.6): 3 algarismos significativos."""
    h = _hand()[nome]
    _, out = _roda(m, nome)
    rf = out['resultado_final']
    assert rf['valor_arredondado'] == h['valor_final']
    if 'unitario_final' in h:
        assert round(rf['unitario_equivalente'], 2) == h['unitario_final']
