"""Resolução do caminho das amostras: pasta do config > raiz do projeto; erro em ausência e ambiguidade."""
import json, shutil, subprocess, sys
import pytest
from conftest import SINT, MOTOR


def _cfg(m, amostras):
    c = json.loads((SINT / 'config.json').read_text(encoding='utf-8')); c['amostras'] = amostras
    return c


def test_relativo_a_pasta_do_config(m, tmp_path):
    (tmp_path / 'trab').mkdir(); shutil.copy(SINT / 'amostras.csv', tmp_path / 'trab' / 'a.csv')
    p, origem = m.resolve_amostras(_cfg(m, 'a.csv'), tmp_path / 'trab' / 'config.json', raiz=tmp_path / 'raiz')
    assert origem == 'pasta_do_config' and p == tmp_path / 'trab' / 'a.csv'


def test_relativo_a_raiz_do_projeto(m, tmp_path):
    (tmp_path / '03_Amostras').mkdir(); (tmp_path / '02_Configs').mkdir()
    shutil.copy(SINT / 'amostras.csv', tmp_path / '03_Amostras' / 'a.csv')
    p, origem = m.resolve_amostras(_cfg(m, '03_Amostras/a.csv'), tmp_path / '02_Configs' / 'c.json', raiz=tmp_path)
    assert origem == 'raiz_do_projeto' and p.resolve() == (tmp_path / '03_Amostras' / 'a.csv').resolve()


def test_absoluto(m, tmp_path):
    shutil.copy(SINT / 'amostras.csv', tmp_path / 'a.csv')
    assert m.resolve_amostras(_cfg(m, str(tmp_path / 'a.csv')), None) == (tmp_path / 'a.csv', 'absoluto')
    with pytest.raises(m.ErroAmostras, match='não encontrado'):
        m.resolve_amostras(_cfg(m, str(tmp_path / 'x.csv')), None)


def test_ausente_lista_caminhos_tentados(m, tmp_path):
    with pytest.raises(m.ErroAmostras) as e:
        m.resolve_amostras(_cfg(m, 'nao_existe.csv'), tmp_path / 'c.json', raiz=tmp_path / 'r')
    assert 'pasta_do_config' in str(e.value) and 'raiz_do_projeto' in str(e.value)


def test_ambiguo(m, tmp_path):
    (tmp_path / 'trab').mkdir()
    shutil.copy(SINT / 'amostras.csv', tmp_path / 'trab' / 'a.csv'); shutil.copy(SINT / 'amostras.csv', tmp_path / 'a.csv')
    with pytest.raises(m.ErroAmostras, match='ambíguo'):
        m.resolve_amostras(_cfg(m, 'a.csv'), tmp_path / 'trab' / 'c.json', raiz=tmp_path)


def test_mesmo_arquivo_nao_e_ambiguo(m, tmp_path):
    shutil.copy(SINT / 'amostras.csv', tmp_path / 'a.csv')
    p, origem = m.resolve_amostras(_cfg(m, 'a.csv'), tmp_path / 'c.json', raiz=tmp_path)
    assert origem == 'pasta_do_config'


@pytest.mark.parametrize('cwd', ['raiz', 'outro'])
def test_cli_de_qualquer_diretorio(tmp_path, cwd):
    from conftest import RAIZ
    d = RAIZ if cwd == 'raiz' else tmp_path
    r = subprocess.run([sys.executable, str(MOTOR), str(SINT / 'config.json'), '--json'], cwd=d, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)['entradas']['amostras']['resolucao'] == 'pasta_do_config'


def test_cli_erro_claro_quando_ausente(tmp_path):
    c = json.loads((SINT / 'config.json').read_text(encoding='utf-8')); c['amostras'] = 'sumiu.csv'
    (tmp_path / 'c.json').write_text(json.dumps(c), encoding='utf-8')
    r = subprocess.run([sys.executable, str(MOTOR), str(tmp_path / 'c.json')], capture_output=True, text=True)
    assert r.returncode == 1 and 'não encontrado' in r.stderr and 'Traceback' not in r.stderr
