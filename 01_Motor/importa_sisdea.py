"""
Importador de relatórios do SisDEA Home 1.60 (PDF "Relatórios Estatísticos – Regressão Linear").

Lê o PDF (via `pdftotext -layout`) e grava, numa pasta:
  amostras.csv          tabela de dados da amostra (seção 17), dicotômicas 1/2 do SisDEA convertidas para 0/1
  config.json           configuração do motor (variáveis e transformações da seção 10, avaliando da seção 18)
  sisdea_esperado.json  resultados que o SisDEA publicou (estatísticas, regressores, estimativas, intervalos)

e, com --conferir, roda o motor e compara (conferencia.json).

  python3 01_Motor/importa_sisdea.py RELATORIO.pdf PASTA_SAIDA [--conferir]

ATENÇÃO: os relatórios trazem endereços, informantes e telefones. A pasta de saída é acervo real e
não deve ser versionada (use Laudos/ ou tests/acervo/, que estão no .gitignore).
"""
import json, math, re, subprocess, sys, unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

IMPORTADOR_VERSAO = '1.0.0'

# transformações como o SisDEA escreve -> como o motor escreve
TRANSF_X = {'x': 'x', '1/x': '1/x', 'ln(x)': 'ln(x)', 'x²': 'x²', '1/x²': '1/x²', 'x½': '√x', '1/x½': '1/√x'}
TRANSF_Y = {'y': 'y', '1/y': '1/y', 'ln(y)': 'ln(y)', 'y²': 'y²', '1/y²': '1/y²', 'y½': '√y', '1/y½': '1/√y'}


class ErroImportacao(ValueError):
    pass


# ---------------------------------------------------------------- utilidades
def _limpa(txt):
    return (txt.replace('\u2010', '-').replace('\u2011', '-').replace('\u2212', '-').replace('\u2013', '-')
               .replace('\xa0', ' ').replace('\u2022', ''))


def br(s):
    """Número no formato do relatório: 3.231,18 / -1,43712776E-05 / 20.260.824."""
    s = s.strip().replace('%', '')
    if re.search(r'[eE]', s):
        return float(s.replace('.', '').replace(',', '.'))
    return float(s.replace('.', '').replace(',', '.'))


NUM = r'-?[\d.]+(?:,\d+)?(?:[eE]-?\d+)?'


def texto_pdf(pdf):
    try:
        out = subprocess.run(['pdftotext', '-layout', str(pdf), '-'], capture_output=True, check=True)
    except FileNotFoundError:
        raise ErroImportacao('pdftotext não encontrado (pacote poppler-utils).')
    except subprocess.CalledProcessError as e:
        raise ErroImportacao(f'Falha ao ler o PDF {pdf}: {e.stderr.decode(errors="ignore")[:200]}')
    return limpa_texto(out.stdout.decode('utf-8', errors='replace'))


def limpa_texto(txt):
    """Normaliza o texto do pdftotext: traços Unicode e rodapés/cabeçalhos de página."""
    txt = _limpa(txt)
    txt = re.sub(r'.*SisDEA Home.*Vers[ãa]o.*\n', '\n', txt)
    txt = re.sub(r'.*pellisistemas\.com\.br.*\n', '\n', txt)
    txt = re.sub(r'.*Relatórios Estatísticos.*Regressão Linear.*\n', '\n', txt)
    return txt


def _secao(txt, ini, fim):
    a = re.search(ini, txt)
    if not a:
        raise ErroImportacao(f'Seção não encontrada: {ini}')
    b = re.search(fim, txt[a.end():]) if fim else None
    return txt[a.end(): a.end() + b.start()] if b else txt[a.end():]


def _norm(s):
    return re.sub(r'\s+', ' ', s.strip().lower().replace('´', '').replace('`', ''))


# ---------------------------------------------------------------- partes do relatório
def le_cabecalho(txt):
    h = {}
    m = re.search(r'Modelo:\s*(.+?)\s{2,}|Modelo:\s*(.+)', txt)
    h['modelo'] = (m.group(1) or m.group(2)).strip() if m else ''
    m = re.search(r'Data do modelo:\s*(.+)', txt)
    h['data_modelo'] = m.group(1).strip() if m else ''
    for k, rx in (('total_dados', r'Total de dados:\s*(\d+)'), ('dados_utilizados', r'Dados utilizados no modelo:\s*(\d+)')):
        m = re.search(rx, txt)
        h[k] = int(m.group(1)) if m else None
    return h


def le_estatisticas(txt):
    e = {}
    m = re.search(r'Coeficiente de correla[çc][ãa]o:\s*(' + NUM + ')', txt); e['r'] = br(m.group(1)) if m else None
    m = re.search(r'Coeficiente de determina[çc][ãa]o:\s*(' + NUM + ')', txt); e['r2'] = br(m.group(1)) if m else None
    m = re.search(r'Fisher\s*-\s*Snedecor:\s*(' + NUM + ')', txt); e['F'] = br(m.group(1)) if m else None
    m = re.search(r'Signific[âa]ncia do modelo \(%\):\s*(' + NUM + ')', txt); e['sigF_pct'] = br(m.group(1)) if m else None
    n = re.findall(r'entre -1(?:,64|,96)?σ e \+ ?1(?:,64|,96)?σ\s+(\d+)%\s+(\d+)%', txt)
    e['normalidade_pct'] = [int(b) for _, b in n] if len(n) == 3 else None
    m = re.search(r'Quantidade de outliers:\s*(\d+)', txt); e['n_outliers'] = int(m.group(1)) if m else None
    return e


def le_regressores(txt):
    """Seção 10: [(nome, transf_sisdea, t, sig%)] na ordem; a linha da dependente traz t/sig do intercepto."""
    sec = _secao(txt, r'TESTES DE HIP[ÓO]TESES', r'CORRELA[ÇC][ÕO]ES PARCIAIS|11\)')
    linhas = []
    rx = re.compile(r'^\s*(.+?)\s{2,}(1/x½|1/x²|1/x|ln\(x\)|x²|x½|x|1/y½|1/y²|1/y|ln\(y\)|y²|y½|y)\s+(' + NUM + r')\s+(' + NUM + r')\s*$')
    for l in sec.splitlines():
        m = rx.match(l)
        if m:
            linhas.append((m.group(1).strip(), m.group(2), br(m.group(3)), br(m.group(4))))
    if not linhas:
        raise ErroImportacao('Regressores (seção 10) não encontrados.')
    return linhas


def le_dependente(txt):
    """Lado esquerdo da equação (seção 9): devolve (nome, transf_sisdea)."""
    sec = _secao(txt, r'EQUA[ÇC][ÃA]O DE REGRESS[ÃA]O[^\n]*\n', None)
    lhs = sec.strip().split('=')[0].strip()
    for pad, tr in ((r'^1/(.+)½$', '1/y½'), (r'^1/(.+)²$', '1/y²'), (r'^1/(.+)$', '1/y'), (r'^ln\s*\((.+)\)$', 'ln(y)'),
                    (r'^(.+)²$', 'y²'), (r'^(.+)½$', 'y½'), (r'^(.+)$', 'y')):
        m = re.match(pad, lhs)
        if m:
            return m.group(1).strip(), tr
    raise ErroImportacao(f'Equação não reconhecida: {lhs!r}')


def le_classificacao(txt, nomes):
    """Seção 3: tipo de cada variável (dicotomica / codigo_alocado / quantitativa). Lê a coluna "Classificação"
    pela posição na página, porque nomes longos quebram em duas linhas no relatório."""
    sec = _secao(txt, r'DESCRI[ÇC][ÃA]O DAS VARI[ÁA]VEIS', r'ESTAT[ÍI]STICAS DESCRITIVAS')
    linhas = sec.splitlines()
    out = {}
    for n in nomes:
        pal = n.split()
        alvo = None
        for k in range(len(pal), 0, -1):            # maior prefixo do nome que inicia uma linha com "Numérica"
            pref = ' '.join(pal[:k]).lower()
            for i, l in enumerate(linhas):
                if l.strip().lower().startswith(pref) and 'numérica' in l.lower():
                    alvo = i; break
            if alvo is not None:
                break
        if alvo is None:
            out[n] = 'quantitativa'; continue
        m = re.search(r'num[ée]rica\s+(\S+)', linhas[alvo], re.I)
        cl = m.group(1).lower() if m else ''
        out[n] = ('dicotomica' if cl.startswith('dicot') else 'codigo_alocado' if cl.startswith('qualitativa') else 'quantitativa')
    return out


def le_descritivas(txt, nomes):
    """Seção 4: {nome: (min, max, media)} das variáveis usadas (dados habilitados)."""
    sec = _secao(txt, r'ESTAT[ÍI]STICAS DESCRITIVAS', r'COEFICIENTES DE CORRELA')
    out = {}
    plano = re.sub(r'[ \t]+', ' ', sec)
    for n in sorted(nomes, key=len, reverse=True):
        m = re.search(re.escape(n) + r'\s+(' + NUM + r')\s+(' + NUM + r')\s+(' + NUM + r')\s+(' + NUM + r')', plano)
        if m:
            out[n] = (br(m.group(1)), br(m.group(2)), br(m.group(4)))
    return out


def le_tabela_numerica(txt):
    """Seção 17, 'Variáveis Numéricas': lista de blocos; cada bloco = {id: (desabilitado, [valores])}."""
    sec = _secao(txt, r'Vari[áa]veis Num[ée]ricas:', r'ESTIMATIVAS DE VALORES')
    rx = re.compile(r'^\s*(\d+)\s+(\*\s+)?((?:' + NUM + r'\s*)+)$')
    blocos, atual, ult = [], {}, 0
    for l in sec.splitlines():
        m = rx.match(l)
        if not m:
            continue
        i = int(m.group(1))
        if i <= ult and atual:
            blocos.append(atual); atual = {}
        ult = i
        atual[i] = (bool(m.group(2)), [br(x) for x in m.group(3).split()])
    if atual:
        blocos.append(atual)
    if not blocos:
        raise ErroImportacao('Tabela de dados numéricos (seção 17) não encontrada.')
    return blocos


def le_avaliando(txt, nomes):
    sec = _secao(txt, r'Dados do im[óo]vel avaliando:', r'Valores d[ae]|Intervalo')
    plano = re.sub(r'[ \t]+', ' ', sec)
    out = {}
    for n in sorted(nomes, key=len, reverse=True):
        m = re.search(r'(?m)^\s*' + re.escape(n) + r'\s+(' + NUM + r')\s+(Sim|Não)', plano)
        if m:
            out[n] = (br(m.group(1)), m.group(2) == 'Sim')
    return out


def le_projecao(txt, nomes):
    """'Dados para a projeção de valores' (quando existe): valores EXATOS do avaliando usados pelo SisDEA."""
    m = re.search(r'Dados para a proje[çc][ãa]o de valores:(.*?)(Valores d[ae]|Intervalo|$)', txt, re.S)
    if not m:
        return {}
    out = {}
    for n in nomes:
        mm = re.search(r'\s' + re.escape(n) + r'\s*=\s*(' + NUM + ')', m.group(1))
        if mm:
            out[n] = br(mm.group(1))
    return out


def le_estimativas(txt):
    sec = _secao(txt, r'ESTIMATIVAS DE VALORES', None)
    e = {}
    cab = re.search(r'Estimativa\s+(.+?)\s+Amplitude', sec)
    colunas = [c.lower() for c in cab.group(1).split()] if cab else ['moda']
    e['colunas'] = colunas
    for rot, k in (('Mínimo', 'min'), ('Médio', 'med'), ('Máximo', 'max')):
        m = re.search(r'Valor ' + rot + r'\s+((?:' + NUM + r'\s+){' + str(len(colunas)) + '})', sec)
        if m:
            vals = [br(x) for x in m.group(1).split()]
            for c, v in zip(colunas, vals):
                e.setdefault(c, {})[k] = v
    m = re.search(r'Valor M[ée]dio\s+(?:' + NUM + r'\s+)+-\s+(I{1,3}|Sem)', sec)
    e['grau_precisao'] = m.group(1) if m else None
    amp = re.findall(r'Valor M[íi]nimo\s+(?:' + NUM + r'\s+)+(' + NUM + r')%', sec) + \
          re.findall(r'Valor M[áa]ximo\s+(?:' + NUM + r'\s+)+(' + NUM + r')%', sec)
    e['amplitude_lados_pct'] = [br(a) for a in amp] if len(amp) == 2 else None
    m = re.search(r'Valores d[ae] (\w+) para', sec)
    if not m:                                   # relatórios sem o bloco final: usa a tabela de estimativas
        e['oficial'] = colunas[0]
        e['unitario'] = dict(e.get(colunas[0], {}))
        e['total'] = {'min': None, 'med': None, 'max': None}
        e['predicao_total'] = e['predicao_unitario'] = e['arbitrio_unitario'] = {'min': None, 'max': None}
        e['sem_bloco_valores'] = True
        return e
    e['oficial'] = m.group(1).lower()
    bloco = _secao(sec, r'Valores d[ae] \w+ para N[íi]vel de Confian[çc]a', None)

    def pega(rx, s=bloco):
        m = re.search(rx, s)
        return br(m.group(1)) if m else None
    tem_vu = re.search(r'Valor Unit[áa]rio', bloco) is not None
    vu = _secao(bloco, r'Valor Unit[áa]rio', r'Valor Total') if tem_vu else ''
    vt = _secao(bloco, r'Valor Total', r'Intervalo Predi')
    ip = _secao(bloco, r'Intervalo Predi[çc][ãa]o', r'Campo de Arb')
    ca = _secao(bloco, r'Campo de Arb[íi]trio', None)
    e['unitario'] = {'min': pega(r'Minimo \(' + NUM + r'%\) = (' + NUM + ')', vu), 'med': pega(r'Médio = (' + NUM + ')', vu),
                     'max': pega(r'Máximo \(' + NUM + r'%\) = (' + NUM + ')', vu)}
    e['total'] = {'min': pega(r'M[íi]nimo(?: \(' + NUM + r'%\))? = (' + NUM + ')', vt), 'med': pega(r'Médio = (' + NUM + ')', vt),
                  'max': pega(r'Máximo(?: \(' + NUM + r'%\))? = (' + NUM + ')', vt)}
    e['predicao_total'] = {'min': pega(r'Mínimo = (' + NUM + ')', ip), 'max': pega(r'Máximo = (' + NUM + ')', ip)}
    e['predicao_unitario'] = {'min': pega(r'Minimo \(' + NUM + r'%\) = (' + NUM + ')', ip),
                              'max': pega(r'Máximo \(' + NUM + r'%\) = (' + NUM + ')', ip)}
    e['arbitrio_unitario'] = {'min': pega(r'RL M[íi]nimo = (' + NUM + ')', ca), 'max': pega(r'RL M[áa]ximo = (' + NUM + ')', ca)}
    return e


def codigos_listados(txt, nome):
    """Valores da escala de códigos alocados descrita na seção 3 (ex.: 1 - Novo, 0,9968 - Entre novo e regular...)."""
    sec = re.sub(r'\s+', ' ', _secao(txt, r'DESCRI[ÇC][ÃA]O DAS VARI[ÁA]VEIS', r'ESTAT[ÍI]STICAS DESCRITIVAS'))
    i = sec.lower().find(nome.lower())
    if i < 0:
        return []
    trecho = sec[i: i + 600]
    fim = re.search(r'\s(Sim|Não)\s', trecho)
    trecho = trecho[: fim.start()] if fim else trecho
    return [br(x) for x in re.findall(r'(\d+(?:,\d+)?)\s*-\s*[A-Za-zÀ-ú]', trecho)]


def _codigo_exato(v, amostra, listados, nome, avisos):
    """O relatório mostra o avaliando com 2 casas (0,67 para 0,6680). Usa o código exato quando o valor exibido
    é o arredondamento de um único código da escala/amostra."""
    cands = {float(c) for c in list(amostra.unique()) + list(listados) if round(float(c), 2) == round(v, 2)}
    if len(cands) == 1:
        c = cands.pop()
        if c != v:
            avisos.append(f'Avaliando "{nome}": valor exibido {v} trocado pelo código exato {c} (arredondamento do relatório).')
        return c
    if len(cands) > 1:
        avisos.append(f'Avaliando "{nome}": valor {v} ambíguo entre os códigos {sorted(cands)}; mantido como exibido.')
    return v


# ---------------------------------------------------------------- montagem
def _casa_coluna(blocos, desc, ja):
    """Acha (bloco, coluna) cujos valores habilitados têm o min/max/média da seção 4."""
    lo, hi, media = desc
    cands = []
    for bi, b in enumerate(blocos):
        ncol = {len(v) for _, v in b.values()}
        if len(ncol) != 1:
            continue
        for ci in range(ncol.pop()):
            if (bi, ci) in ja:
                continue
            x = np.array([v[ci] for d, v in b.values() if not d])
            if len(x) and math.isclose(x.min(), lo, rel_tol=1e-6, abs_tol=0.006) and \
               math.isclose(x.max(), hi, rel_tol=1e-6, abs_tol=0.006) and math.isclose(x.mean(), media, rel_tol=2e-4, abs_tol=0.006):
                cands.append((bi, ci))
    return cands


def le_residuos(txt):
    """Seção 13 (tabela de resíduos): {id: valor observado}. Identifica a coluna da dependente sem depender
    dos rótulos da seção 4, que em alguns relatórios saem trocados."""
    try:
        sec = _secao(txt, r'TABELA DE RES[ÍI]DUOS', r'TABELA DE FUNDAMENTA|GR[ÁA]FICOS')
    except ErroImportacao:
        return {}
    rx = re.compile(r'^\s*(\d+)\s+(' + NUM + r')\s+(' + NUM + r')\s+(' + NUM + r')\s+(' + NUM + r')%')
    return {int(m.group(1)): br(m.group(2)) for m in map(rx.match, sec.splitlines()) if m}


def _colunas(blocos):
    out = []
    for bi, b in enumerate(blocos):
        ncol = {len(v) for _, v in b.values()}
        if len(ncol) == 1:
            out += [(bi, ci) for ci in range(ncol.pop())]
    return out


def _vetor(blocos, col, ids):
    bi, ci = col
    return np.array([blocos[bi][i][1][ci] for i in ids], dtype=float)


def _t_modelo(blocos, dep_col, var_cols, dep_tr, trs, ids):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import motor_nbr14653 as m
    with np.errstate(all='ignore'):
        y = m.TY[TRANSF_Y[dep_tr]][0](_vetor(blocos, dep_col, ids))
        X = np.column_stack([np.ones(len(ids))] + [m.T[TRANSF_X[t]][0](_vetor(blocos, c, ids)) for c, t in zip(var_cols, trs)])
    if not (np.isfinite(X).all() and np.isfinite(y).all()):
        return None
    try:
        return m.ols(X, y)['t'][1:]
    except Exception:
        return None


def atribui_colunas(txt, blocos, dep_nome, dep_tr, variaveis, desc, avisos):
    """Associa cada variável a uma coluna da seção 17. Dependente: pela tabela de resíduos (ou seção 4).
    Independentes: pelos rótulos da seção 4, conferidos pelos t da seção 10; se não reproduzirem os t (rótulos
    trocados no relatório), testa as permutações das colunas candidatas e fica com a que reproduz os t."""
    import itertools
    todas = _colunas(blocos)
    dep_b = None
    obs = le_residuos(txt)
    if obs:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import motor_nbr14653 as m
        ids_o = sorted(obs); alvo = np.array([obs[i] for i in ids_o])
        g = m.TY[TRANSF_Y[dep_tr]][0]
        for c in todas:
            if all(i in blocos[c[0]] for i in ids_o):
                v = _vetor(blocos, c, ids_o)
                with np.errstate(all='ignore'):
                    gv = g(v)
                if np.allclose(v, alvo, rtol=1e-6, atol=0.006) or \
                   (np.isfinite(gv).all() and np.allclose(gv, alvo, rtol=5e-3, atol=0)):
                    dep_b = c; break
    if dep_b is None and dep_nome in desc:
        c = _casa_coluna(blocos, desc[dep_nome], set())
        dep_b = c[0] if len(c) == 1 else None
    if dep_b is None:
        raise ErroImportacao('Coluna da variável dependente não identificada (tabela de resíduos e seção 4).')
    ids = [i for i, (d, _) in blocos[dep_b[0]].items() if not d]
    nomes = [v[0] for v in variaveis]; trs = [v[1] for v in variaveis]; t_pub = np.array([v[2] for v in variaveis])

    def erro(cs):
        t = _t_modelo(blocos, dep_b, cs, dep_tr, trs, ids)
        return math.inf if t is None else float(np.max(np.abs(t - t_pub) / np.maximum(1.0, np.abs(t_pub))))
    # 1) pelos rótulos da seção 4
    cand_rot, ja = [], {dep_b}
    for n in nomes:
        c = _casa_coluna(blocos, desc[n], ja) if n in desc else []
        cand_rot.append(c[0] if len(c) == 1 else None)
        if cand_rot[-1]:
            ja.add(cand_rot[-1])
    e_rot = erro(cand_rot) if None not in cand_rot else math.inf
    if e_rot <= 0.02:
        return dict(zip([dep_nome] + nomes, [dep_b] + cand_rot))
    # 2) permutações das colunas candidatas: a que melhor reproduz os t publicados
    cands = {c for d in desc.values() for c in _casa_coluna(blocos, d, {dep_b})}
    if len(cands) < len(nomes):
        cands = set(todas) - {dep_b}
    melhor, e_melhor = None, math.inf
    for perm in itertools.islice(itertools.permutations(sorted(cands), len(nomes)), 200000):
        e = erro(list(perm))
        if e < e_melhor:
            melhor, e_melhor = list(perm), e
    if e_rot <= e_melhor + 0.01:
        melhor, e_melhor = cand_rot, e_rot
    if melhor is None or e_melhor > 0.15:
        raise ErroImportacao(f'Não foi possível associar as variáveis às colunas reproduzindo os t da seção 10 '
                             f'(menor erro relativo {e_melhor:.3f}).')
    if melhor is not cand_rot:
        avisos.append('Seção 4 do relatório com rótulos inconsistentes: colunas identificadas pelos t da seção 10.')
    if e_melhor > 0.02:
        avisos.append(f'Os t recalculados diferem dos publicados em até {e_melhor * 100:.1f}% (dados impressos arredondados?).')
    return dict(zip([dep_nome] + nomes, [dep_b] + melhor))


def importa(pdf, pasta):
    """Importa um relatório PDF do SisDEA para `pasta` (amostras.csv, config.json, sisdea_esperado.json)."""
    pdf = Path(pdf)
    return importa_texto(texto_pdf(pdf), pasta, pdf.name)


def importa_texto(txt, pasta, fonte='relatorio'):
    """Mesmo que `importa`, a partir do texto já extraído (pdftotext -layout)."""
    pasta = Path(pasta)
    txt = limpa_texto(txt)
    cab, est = le_cabecalho(txt), le_estatisticas(txt)
    regs = le_regressores(txt)
    dep_nome, dep_tr = le_dependente(txt)
    variaveis = [r for r in regs if _norm(r[0]) != _norm(dep_nome)]
    intercepto = [r for r in regs if _norm(r[0]) == _norm(dep_nome)]
    nomes = [v[0] for v in variaveis]
    classe = le_classificacao(txt, nomes)
    desc = le_descritivas(txt, nomes + [dep_nome])
    blocos = le_tabela_numerica(txt)
    avisos = []
    cols = atribui_colunas(txt, blocos, dep_nome, dep_tr, variaveis, desc, avisos)
    ids = sorted(set().union(*[set(b) for b in blocos]))
    slug = {n: re.sub(r'[^a-z0-9]+', '_', unicodedata.normalize('NFKD', _norm(n)).encode('ascii', 'ignore').decode()).strip('_') or f'v{i}'
            for i, n in enumerate([dep_nome] + nomes)}
    linhas = []
    for i in ids:
        des = blocos[cols[dep_nome][0]][i][0]
        r = {'id': i, 'habilitado': 0 if des else 1}
        for n, (bi, ci) in cols.items():
            r[slug[n]] = blocos[bi][i][1][ci]
        linhas.append(r)
    df = pd.DataFrame(linhas)
    av_raw = le_avaliando(txt, nomes)
    faltam = [n for n in nomes if n not in av_raw]
    if faltam:
        raise ErroImportacao(f'Dados do avaliando não encontrados para: {faltam}')
    av = {}
    proj = le_projecao(txt, nomes)
    for n in nomes:
        v = av_raw[n][0]
        if n in proj:
            if proj[n] != v:
                avisos.append(f'Avaliando "{n}": usado o valor exato da projeção ({proj[n]}) no lugar do exibido ({v}).')
            v = proj[n]
        if classe[n] == 'dicotomica':
            vals = set(df.loc[df.habilitado == 1, slug[n]].unique())
            if vals <= {1.0, 2.0}:
                df[slug[n]] = df[slug[n]] - 1; v -= 1
                avisos.append(f'Dicotômica "{n}" convertida de 1/2 (SisDEA) para 0/1; o intercepto muda, a estimativa não.')
        if classe[n] == 'codigo_alocado' and n not in proj:
            v = _codigo_exato(v, df.loc[df.habilitado == 1, slug[n]], codigos_listados(txt, n), n, avisos)
        av[slug[n]] = v
    estm = le_estimativas(txt)
    oficial = estm.get(estm['oficial']) or estm.get('moda') or {}
    unitario = _norm(dep_nome).startswith('valor unit')
    if unitario:
        if estm['total'].get('med') and estm['unitario'].get('med'):
            area = estm['total']['med'] / estm['unitario']['med']
        else:
            cand = [n for n in nomes if re.match(r'[áa]rea (privativa|constru)', _norm(n))]
            if not cand:
                raise ErroImportacao('Relatório sem valor total e sem variável de área para derivar a área do avaliando.')
            area = av[slug[cand[0]]]
            avisos.append(f'Relatório sem o bloco de valores totais: área do avaliando tomada de "{cand[0]}" ({area}).')
        av['area_unitario'] = round(area, 4)
    cfg = {
        'titulo': f"SisDEA: {cab['modelo']} ({cab['data_modelo']})",
        'amostras': 'amostras.csv',
        'dependente': {'nome': dep_nome, 'coluna': slug[dep_nome], 'transf': TRANSF_Y[dep_tr], 'unitario': unitario},
        'variaveis': [dict({'nome': n, 'coluna': slug[n], 'transf': TRANSF_X[t]},
                           **({'dicotomica': True} if classe[n] == 'dicotomica' else {}),
                           **({'codigo_alocado': True} if classe[n] == 'codigo_alocado' and
                              df[slug[n]].dropna().apply(float.is_integer).all() else {}))
                      for n, t, _, _ in variaveis],
        'avaliando': av,
        'item1_caracterizacao': 3, 'item3_identificacao': 2, 'perfil': 'caixa',
    }
    if unitario:
        cfg['coluna_area_unitario'] = 'area_unitario'
    esperado = {
        'fonte': fonte, 'importador_versao': IMPORTADOR_VERSAO, 'cabecalho': cab, 'estatisticas': est,
        'dependente': {'nome': dep_nome, 'transf_sisdea': dep_tr},
        'intercepto': {'t': intercepto[0][2], 'sig_pct': intercepto[0][3]} if intercepto else None,
        'regressores': [{'nome': n, 'transf_sisdea': t, 't': tt, 'sig_pct': s} for n, t, tt, s in variaveis],
        'classificacao': classe, 'estimativas': estm, 'avisos': avisos,
        'area_derivada': cfg['avaliando'].get('area_unitario'),
    }
    pasta.mkdir(parents=True, exist_ok=True)
    df.to_csv(pasta / 'amostras.csv', index=False)
    (pasta / 'config.json').write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding='utf-8')
    (pasta / 'sisdea_esperado.json').write_text(json.dumps(esperado, ensure_ascii=False, indent=1), encoding='utf-8')
    return cfg, esperado


# ---------------------------------------------------------------- conferência motor × SisDEA
def conferir(pasta):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import motor_nbr14653 as motor
    pasta = Path(pasta)
    esp = json.loads((pasta / 'sisdea_esperado.json').read_text(encoding='utf-8'))
    out = motor.executar(pasta / 'config.json')
    d, e = out['diagnosticos'], esp['estimativas']
    s2 = d['erro_padrao_regressao'] ** 2
    vc = out['estimativa']['unitario']['central'] if out['modelo']['dependente']['unitario'] else out['estimativa']['total']['central']
    # na escala transformada ln(y): moda = exp(ẑ - s²), mediana = exp(ẑ), média = exp(ẑ + s²/2)
    moda_ln = vc * math.exp(-s2) if out['modelo']['dependente']['transformacao'] == 'ln(y)' else None
    ref = e.get('unitario') if out['modelo']['dependente']['unitario'] else e.get('total')
    tab = {}
    for c in ('moda', 'mediana', 'media', 'média'):
        if c in e:
            tab[c.replace('é', 'e')] = e[c]

    def dif(a, b):
        return None if a is None or b in (None, 0) else (a / b - 1) * 100
    regs = [{'nome': r['nome'], 'sig_sisdea': r['sig_pct'], 'sig_motor': c['significancia_pct'],
             't_sisdea': r['t'], 't_motor': c['t']} for r, c in zip(esp['regressores'], out['coeficientes'][1:])]
    res = {
        'fonte': esp['fonte'], 'n': [esp['cabecalho']['dados_utilizados'], out['amostra']['n_efetiva']],
        'r2': [esp['estatisticas']['r2'], d['r2']], 'F': [esp['estatisticas']['F'], d['F']],
        'transf_dependente': out['modelo']['dependente']['transformacao'], 'oficial_sisdea': e.get('oficial'),
        'central_sisdea_oficial': ref['med'] if ref else None, 'central_motor': vc,
        'dif_central_pct': dif(vc, ref['med'] if ref else None),
        'moda_lognormal_motor': moda_ln, 'dif_moda_lognormal_pct': dif(moda_ln, ref['med']) if moda_ln and ref else None,
        'colunas_sisdea': tab,
        'ic_sisdea': [ref['min'], ref['max']] if ref else None,
        'ic_motor': [out['intervalo_confianca_80']['unitario']['min'], out['intervalo_confianca_80']['unitario']['max']]
        if out['modelo']['dependente']['unitario'] else [out['intervalo_confianca_80']['total']['min'], out['intervalo_confianca_80']['total']['max']],
        'grau_precisao': [e.get('grau_precisao'), out['precisao']['grau']],
        'max_dif_t_rel_pct': max(abs(dif(r['t_motor'], r['t_sisdea']) or 0) for r in regs),
        'regressores': regs, 'grau_fund_motor': out['fundamentacao']['grau'],
        'alertas_motor': [a['codigo'] for a in out['alertas'] if a['codigo'] != 'DICA_GRAU'],
        'inconclusivo': any('ambíguo' in a for a in esp['avisos']),
    }
    (pasta / 'conferencia.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    return res


if __name__ == '__main__':
    if len(sys.argv) < 3:
        print(__doc__); sys.exit(2)
    try:
        cfg, esp = importa(sys.argv[1], sys.argv[2])
    except ErroImportacao as e:
        print(f'Erro: {e}', file=sys.stderr); sys.exit(1)
    for a in esp['avisos']:
        print('Aviso:', a, file=sys.stderr)
    print(f"Importado: {len(cfg['variaveis'])} variáveis, dependente {cfg['dependente']['transf']}, pasta {sys.argv[2]}")
    if '--conferir' in sys.argv:
        r = conferir(sys.argv[2])
        print(json.dumps({k: r[k] for k in ('n', 'r2', 'F', 'central_sisdea_oficial', 'central_motor', 'dif_central_pct',
                                            'dif_moda_lognormal_pct', 'grau_precisao')}, ensure_ascii=False, indent=1))
