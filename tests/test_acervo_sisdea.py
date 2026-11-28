"""Conferência motor × SisDEA nos relatórios REAIS importados (tests/acervo/sisdea/, fora do git).
Sem o acervo local, é pulado. Critério: R² e valor oficial do SisDEA (moda) dentro do arredondamento do relatório."""
import json
import pytest
from conftest import ACERVO

PASTAS = sorted(p for p in (ACERVO / 'sisdea').glob('*/') if (p / 'sisdea_esperado.json').exists()) \
    if (ACERVO / 'sisdea').exists() else []
_C = ACERVO / 'sisdea' / '_classificacao.json'
CLASSE = json.loads(_C.read_text(encoding='utf-8'))['casos'] if _C.exists() else {}
pytestmark = pytest.mark.skipif(not PASTAS, reason='relatórios SisDEA reais ausentes (não versionados)')


@pytest.mark.parametrize('pasta', PASTAS, ids=[p.name for p in PASTAS])
def test_motor_reproduz_sisdea(m, pasta):
    esp = json.loads((pasta / 'sisdea_esperado.json').read_text(encoding='utf-8'))
    exato = CLASSE.get(pasta.name, 'exato') == 'exato'
    out = m.executar(pasta / 'config.json')
    assert out['amostra']['n_efetiva'] == esp['cabecalho']['dados_utilizados']
    # exato: só o arredondamento do relatório; aproximado: avaliando/dados impressos com poucas casas (≤ 1%)
    assert out['diagnosticos']['r2'] == pytest.approx(esp['estatisticas']['r2'], abs=5e-5 if exato else 5e-3)
    k = 'unitario' if out['modelo']['dependente']['unitario'] else 'total'
    ln = out['estimativa']['lognormal']
    oficial = ln[k]['moda']['central'] if ln else out['estimativa'][k]['central']
    assert oficial == pytest.approx(esp['estimativas'][k]['med'], rel=1e-4 if exato else 1e-2)
    if exato:
        assert out['precisao']['grau'] == esp['estimativas']['grau_precisao']
