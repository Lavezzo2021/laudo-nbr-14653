"""
Motor de cálculo NBR 14653-2:2011 — Regressão linear múltipla (inferência estatística)
Autor: gerado para Alex Lavezzo.  Uso:
    python3 motor_nbr14653.py config.json  [--busca]
O config.json define: arquivo de amostras (CSV), variável dependente, variáveis independentes
com transformação, dados do avaliando, caracterização/identificação (itens 1 e 3 da Tabela 1).

Interface Python para o aplicativo: ver `executar()` no fim do arquivo e docs/API_MOTOR.md.
"""
import json, sys, itertools, math, warnings
warnings.filterwarnings('ignore')
import numpy as np, pandas as pd
from scipy import stats

# ---------------------------------------------------------------- transformações
T = {
    'x':      (lambda v: v,            'x'),
    '1/x':    (lambda v: 1.0 / v,      '1/x'),
    'ln(x)':  (lambda v: np.log(v),    'ln(x)'),
    'x²':     (lambda v: v ** 2,       'x²'),
    '√x':     (lambda v: np.sqrt(v),   '√x'),
    '1/x²':   (lambda v: 1.0 / v ** 2, '1/x²'),
    '1/√x':   (lambda v: 1.0 / np.sqrt(v), '1/√x'),
}
# transformação da dependente: (direta, inversa)
TY = {
    'y':     (lambda v: v,           lambda z: z),
    '1/y':   (lambda v: 1.0 / v,     lambda z: 1.0 / z),
    'ln(y)': (lambda v: np.log(v),   lambda z: np.exp(z)),
    'y²':    (lambda v: v ** 2,      lambda z: np.sqrt(z)),
    '√y':    (lambda v: np.sqrt(v),  lambda z: z ** 2),
    '1/y²':  (lambda v: 1.0 / v**2,  lambda z: 1.0 / np.sqrt(z)),
    '1/√y':  (lambda v: 1.0 / np.sqrt(v), lambda z: 1.0 / z ** 2),
}
DICOT_OK = {'x'}  # dicotômicas só na forma direta


def ols(X, y):
    n, p = X.shape
    # escalona colunas para evitar perda de precisão (ex.: área² ~1e4 e 1/CUB ~1e-4)
    esc = np.abs(X).max(axis=0); esc[esc == 0] = 1.0
    Xs = X / esc
    Q, R = np.linalg.qr(Xs)
    Rinv = np.linalg.inv(R)
    bs = Rinv @ (Q.T @ y)
    b = bs / esc
    XtX_inv = (Rinv @ Rinv.T) / np.outer(esc, esc)
    yhat = X @ b
    e = y - yhat
    dfe = n - p
    sse = float(e @ e)
    s2 = sse / dfe
    se = np.sqrt(np.diag(XtX_inv) * s2)
    t = b / se
    sig = 2 * stats.t.sf(np.abs(t), dfe)
    sst = float(((y - y.mean()) ** 2).sum())
    ssr = sst - sse
    k = p - 1
    F = (ssr / k) / s2
    sigF = stats.f.sf(F, k, dfe)
    r2 = 1 - sse / sst
    r2a = 1 - (1 - r2) * (n - 1) / dfe
    h = np.einsum('ij,jk,ik->i', X, XtX_inv, X)
    with np.errstate(all='ignore'):
        cook = (e ** 2 / (p * s2)) * h / (1 - h) ** 2
    return dict(b=b, se=se, t=t, sig=sig, yhat=yhat, e=e, s=math.sqrt(s2), dfe=dfe, n=n, k=k,
                r2=r2, r2a=r2a, r=math.sqrt(r2), F=F, sigF=sigF, sse=sse, ssr=ssr, sst=sst,
                XtX_inv=XtX_inv, h=h, cook=cook)


def monta_X(df, vars_cfg):
    cols = [np.ones(len(df))]
    for v in vars_cfg:
        cols.append(T[v['transf']][0](df[v['coluna']].astype(float).values))
    return np.column_stack(cols)


def linha_X(av, vars_cfg):
    return np.array([1.0] + [T[v['transf']][0](float(av[v['coluna']])) for v in vars_cfg])


# ---------------------------------------------------------------- enquadramento (Tabela 1 e 2, NBR 14653-2:2011)
def pontos_item2(n, k):
    if n >= 6 * (k + 1): return 3
    if n >= 4 * (k + 1): return 2
    if n >= 3 * (k + 1): return 1
    return 0

def pontos_item5(max_sig):
    return 3 if max_sig <= 10 else 2 if max_sig <= 20 else 1 if max_sig <= 30 else 0

def pontos_item6(sigF):
    return 3 if sigF <= 1 else 2 if sigF <= 2 else 1 if sigF <= 5 else 0

def grau_fundamentacao(p):
    """p: dict item->pontos (1..6). Retorna 'III','II','I' ou 'Sem enquadramento'."""
    tot = sum(p.values())
    obrig = [2, 4, 5, 6]
    demais = [1, 3]
    if tot >= 16 and all(p[i] == 3 for i in obrig) and all(p[i] >= 2 for i in demais):
        return 'III', tot
    if tot >= 10 and all(p[i] >= 2 for i in obrig) and all(p[i] >= 1 for i in demais):
        return 'II', tot
    if tot >= 6 and all(p[i] >= 1 for i in p):
        return 'I', tot
    return 'Sem enquadramento', tot

def grau_precisao(amp_pct):
    return 'III' if amp_pct <= 30 else 'II' if amp_pct <= 40 else 'I' if amp_pct <= 50 else 'Sem enquadramento'


# ---------------------------------------------------------------- extrapolação (item 4)
def extrapolacao(df, vars_cfg, av, fit, ty_inv, xa):
    det = []
    n_ext = 0
    ok_limites = True
    for j, v in enumerate(vars_cfg):
        c = v['coluna']; val = float(av[c])
        lo, hi = float(df[c].min()), float(df[c].max())
        ext = val < lo or val > hi
        info = dict(variavel=v['nome'], valor=val, min=lo, max=hi, extrapola=ext)
        if ext:
            n_ext += 1
            if v.get('dicotomica'):
                ok_limites = False
            if val > 2 * hi or val < lo / 2:
                ok_limites = False
            fronteira = hi if val > hi else lo
            xf = xa.copy(); xf[j + 1] = T[v['transf']][0](fronteira)
            vf = ty_inv(float(xf @ fit['b'])); va = ty_inv(float(xa @ fit['b']))
            info['dif_fronteira_pct'] = abs(va / vf - 1) * 100
        det.append(info)
    if n_ext == 0:
        pts = 3
    else:
        difs = [d['dif_fronteira_pct'] for d in det if d['extrapola']]
        if n_ext == 1 and ok_limites and difs[0] <= 15: pts = 2
        elif ok_limites and max(difs) <= 20: pts = 1
        else: pts = 0
    return pts, det


# ---------------------------------------------------------------- avaliação completa
def avaliar(cfg, df_all):
    df = df_all[df_all[cfg.get('coluna_habilitado', 'habilitado')] == 1].reset_index(drop=True)
    vars_cfg = cfg['variaveis']
    ycol = cfg['dependente']['coluna']
    ty, ty_inv = TY[cfg['dependente']['transf']]
    X = monta_X(df, vars_cfg)
    y = ty(df[ycol].astype(float).values)
    fit = ols(X, y)
    n, k = fit['n'], fit['k']

    # normalidade
    z = fit['e'] / fit['s']
    normal = {f'±{c}': float(np.mean(np.abs(z) <= c) * 100) for c in (1, 1.64, 1.96)}
    ks = stats.kstest(z, 'norm')
    outl = df.loc[np.abs(z) > 2, 'id'].tolist()

    # multicolinearidade (VIF)
    vif = []
    for j in range(1, X.shape[1]):
        others = np.delete(X, j, axis=1)
        bj = np.linalg.lstsq(others, X[:, j], rcond=None)[0]
        res = X[:, j] - others @ bj
        r2j = 1 - (res @ res) / ((X[:, j] - X[:, j].mean()) @ (X[:, j] - X[:, j].mean()))
        vif.append(1 / (1 - r2j) if r2j < 1 else float('inf'))

    # avaliando
    av = cfg['avaliando']
    xa = linha_X(av, vars_cfg)
    zc = float(xa @ fit['b'])
    se_m = fit['s'] * math.sqrt(float(xa @ fit['XtX_inv'] @ xa))
    se_p = fit['s'] * math.sqrt(1 + float(xa @ fit['XtX_inv'] @ xa))
    tc = stats.t.ppf(0.90, fit['dfe'])  # IC 80% bicaudal
    lims = sorted([ty_inv(zc - tc * se_m), ty_inv(zc + tc * se_m)])
    limp = sorted([ty_inv(zc - tc * se_p), ty_inv(zc + tc * se_p)])
    vc = ty_inv(zc)
    amp = (lims[1] - lims[0]) / vc * 100
    area = float(av[cfg.get('coluna_area_unitario', 'area_privativa')]) if cfg['dependente'].get('unitario', True) else 1.0

    # graus
    sig_reg = [float(s * 100) for s in fit['sig'][1:]]
    pts_ext, det_ext = extrapolacao(df, vars_cfg, av, fit, ty_inv, xa)
    pts = {1: cfg.get('item1_caracterizacao', 3), 2: pontos_item2(n, k), 3: cfg.get('item3_identificacao', 2),
           4: pts_ext, 5: pontos_item5(max(sig_reg)), 6: pontos_item6(fit['sigF'] * 100)}
    gf, tot = grau_fundamentacao(pts)
    gp = grau_precisao(amp)

    # elasticidade no ponto do avaliando (variação % do valor para +1% na variável)
    elast = []
    for j, v in enumerate(vars_cfg):
        if v.get('dicotomica'): elast.append(None); continue
        x2 = av.copy(); x2[v['coluna']] = float(av[v['coluna']]) * 1.01
        v2 = ty_inv(float(linha_X(x2, vars_cfg) @ fit['b']))
        elast.append((v2 / vc - 1) * 100)

    # coerência de sinais: efeito de aumentar a variável sobre o VALOR (não sobre y transformado)
    sinais = []
    for j, v in enumerate(vars_cfg):
        x1 = dict(av); x2 = dict(av)
        if v.get('dicotomica'):
            x1[v['coluna']] = 0; x2[v['coluna']] = 1
        else:
            x2[v['coluna']] = float(av[v['coluna']]) * 1.01
        d = ty_inv(float(linha_X(x2, vars_cfg) @ fit['b'])) - ty_inv(float(linha_X(x1, vars_cfg) @ fit['b']))
        obs = '+' if d > 0 else '-'
        esp = v.get('sinal_esperado')
        sinais.append(dict(variavel=v['nome'], observado=obs, esperado=esp, coerente=(esp is None or esp == obs)))

    # o que falta para subir de grau
    dicas = []
    for s in sinais:
        if not s['coerente']:
            dicas.append(f"Sinal incoerente: {s['variavel']} reduz/aumenta o valor ao contrário do esperado ({s['observado']} vs {s['esperado']}). Revise o modelo.")
    if pts[2] < 3: dicas.append(f'Faltam {6*(k+1)-n} dados para o grau III no item 2 (mín. {6*(k+1)}).')
    if pts[5] < 3:
        piores = [vars_cfg[i]['nome'] for i, s in enumerate(sig_reg) if s > 10]
        dicas.append('Regressores com significância > 10% (impedem grau III no item 5): ' + ', '.join(piores) + '.')
    if pts[4] < 3: dicas.append('Há extrapolação: grau III no item 4 exige avaliando dentro da amplitude amostral.')
    if pts[3] < 3: dicas.append('Item 3 em grau III exige foto e características conferidas pelo autor para todos os dados.')
    if max(vif) > 10: dicas.append('Multicolinearidade alta (VIF > 10): considere retirar ou combinar variáveis correlacionadas.')

    return dict(
        n_total=int(len(df_all)), n=n, k=k, fit=fit, df=df, z=z,
        normalidade=normal, ks_p=float(ks.pvalue), outliers=outl, vif=vif,
        coef=[dict(variavel='Intercepto', transf='', b=float(fit['b'][0]), t=float(fit['t'][0]), sig=float(fit['sig'][0] * 100))] +
             [dict(variavel=v['nome'], transf=v['transf'], b=float(fit['b'][j + 1]), t=float(fit['t'][j + 1]),
                   sig=float(fit['sig'][j + 1] * 100), vif=vif[j], elasticidade=elast[j]) for j, v in enumerate(vars_cfg)],
        unit=dict(central=vc, ic_min=lims[0], ic_max=lims[1], pred_min=limp[0], pred_max=limp[1],
                  arb_min=vc * 0.85, arb_max=vc * 1.15),
        total=dict(central=vc * area, ic_min=lims[0] * area, ic_max=lims[1] * area,
                   arb_min=vc * 0.85 * area, arb_max=vc * 1.15 * area),
        amplitude_pct=amp, amp_inf=(1 - lims[0] / vc) * 100, amp_sup=(lims[1] / vc - 1) * 100,
        sinais=sinais, pontos=pts, grau_fund=gf, pontos_total=tot, grau_prec=gp, extrapolacao=det_ext, dicas=dicas,
        equacao=equacao(cfg, fit))


def equacao(cfg, fit):
    s = f"{cfg['dependente']['transf'].replace('y', cfg['dependente']['nome'])} = {fit['b'][0]:.10g}"
    for j, v in enumerate(cfg['variaveis']):
        b = fit['b'][j + 1]
        termo = v['transf'].replace('x', v['nome'])
        s += f" {'+' if b >= 0 else '-'} {abs(b):.10g} × {termo}"
    return s


# ---------------------------------------------------------------- busca automática de transformações
def busca(cfg, df_all, max_comb=200000):
    df = df_all[df_all[cfg.get('coluna_habilitado', 'habilitado')] == 1].reset_index(drop=True)
    vars_cfg = cfg['variaveis']
    ycol = cfg['dependente']['coluna']
    opts = [(['x'] if v.get('dicotomica') else list(T)) for v in vars_cfg]
    av = cfg['avaliando']
    melhores = []
    total = np.prod([len(o) for o in opts]) * len(TY)
    if total > max_comb:
        print(f'Combinações demais ({total}); limitando transformações a x, 1/x, ln(x), x²')
        opts = [(['x'] if v.get('dicotomica') else ['x', '1/x', 'ln(x)', 'x²']) for v in vars_cfg]
    for tyk, (ty, _) in TY.items():
        y = ty(df[ycol].astype(float).values)
        for combo in itertools.product(*opts):
            vc = [dict(v, transf=t) for v, t in zip(vars_cfg, combo)]
            try:
                f = ols(monta_X(df, vc), y)
            except Exception:
                continue
            ms = float(max(f['sig'][1:]) * 100)
            # descarta modelos com sinal incoerente
            inv = TY[tyk][1]; coerente = True
            for j, v in enumerate(vc):
                esp = v.get('sinal_esperado')
                if not esp: continue
                x1 = dict(av); x2 = dict(av)
                if v.get('dicotomica'): x1[v['coluna']] = 0; x2[v['coluna']] = 1
                else: x2[v['coluna']] = float(av[v['coluna']]) * 1.01
                d = inv(float(linha_X(x2, vc) @ f['b'])) - inv(float(linha_X(x1, vc) @ f['b']))
                if ('+' if d > 0 else '-') != esp: coerente = False; break
            if not coerente: continue
            z = f['e'] / f['s']
            pn = float(np.mean(np.abs(z) <= 1.96) * 100)
            melhores.append((ms <= 10, -ms if ms > 10 else 0, f['r2'], tyk, combo, ms, pn))
    melhores.sort(key=lambda m: (m[0], m[2] if m[0] else m[1]), reverse=True)
    return melhores[:15]


def fmt(v, d=2):
    return f'{v:,.{d}f}'.replace(',', 'X').replace('.', ',').replace('X', '.')


def relatorio_txt(r, cfg):
    f = r['fit']
    L = []
    L.append(f"MODELO: {cfg.get('titulo','')}")
    L.append(f"Dados: {r['n_total']} coletados, {r['n']} utilizados | Variáveis independentes: {r['k']}")
    L.append(f"R = {f['r']:.7f}  R² = {f['r2']:.7f}  R² ajust. = {f['r2a']:.7f}")
    L.append(f"F = {f['F']:.2f}  Significância do modelo = {f['sigF']*100:.4f}%")
    L.append('Equação: ' + r['equacao'])
    L.append('\nRegressores:')
    for c in r['coef']:
        L.append(f"  {c['variavel']:<32}{c['transf']:<7} b={c['b']:< 14.6g} t={c['t']:>7.2f}  sig={c['sig']:>6.2f}%" +
                 (f"  VIF={c['vif']:.2f}" if 'vif' in c else ''))
    L.append(f"\nNormalidade (±1 / ±1,64 / ±1,96): {r['normalidade']['±1']:.0f}% / {r['normalidade']['±1.64']:.0f}% / {r['normalidade']['±1.96']:.0f}%  (68/90/95 esperado)  KS p={r['ks_p']:.3f}")
    L.append(f"Outliers (|resíduo/DP|>2): {len(r['outliers'])} -> {r['outliers']}")
    u, t = r['unit'], r['total']
    L.append(f"\nValor unitário: central {fmt(u['central'])} | IC80% {fmt(u['ic_min'])} – {fmt(u['ic_max'])} | arbítrio {fmt(u['arb_min'])} – {fmt(u['arb_max'])}")
    L.append(f"Valor total:    central R$ {fmt(t['central'])} | IC80% R$ {fmt(t['ic_min'])} – R$ {fmt(t['ic_max'])}")
    L.append(f"Amplitude IC80%: {r['amplitude_pct']:.2f}% (-{r['amp_inf']:.2f}% / +{r['amp_sup']:.2f}%) -> Precisão grau {r['grau_prec']}")
    L.append('Sinais: ' + ', '.join(f"{s['variavel']} {s['observado']}{'' if s['coerente'] else ' (INCOERENTE)'}" for s in r['sinais']))
    L.append(f"\nFundamentação: itens {r['pontos']} -> {r['pontos_total']} pontos -> Grau {r['grau_fund']}")
    for d in r['dicas']: L.append('  • ' + d)
    return '\n'.join(L)


# ---------------------------------------------------------------- leitura da planilha "Banco de Amostras"
MAPA_COLUNAS = {
    'ID': 'id', 'Usar': 'habilitado', 'Evento': 'evento_txt', 'Data': 'data', 'Endereço': 'endereco', 'Nº': 'numero',
    'Bairro': 'bairro', 'Cidade': 'cidade', 'Valor total (R$)': 'valor_total', 'Área terreno (m²)': 'area_terreno',
    'Área construída (m²)': 'area_privativa', 'Área edícula (m²)': 'area_edicula', 'Valor unitário (R$/m²)': 'valor_unitario',
    'Distância ao centro (km)': 'dist_centro', 'Padrão': 'padrao_txt', 'CUB (R$/m²)': 'padrao_cub',
    'Estado de conservação': 'conservacao_txt', 'Coef. conservação': 'conservacao', 'Dormitórios': 'dormitorios',
    'Suítes': 'qtd_suites', 'Banheiros': 'banheiros', 'Vagas': 'vagas', 'Esquina (0/1)': 'esquina',
    'Churrasqueira (0/1)': 'churrasqueira', 'Piscina (0/1)': 'piscina', 'Índice fiscal': 'indice_fiscal',
    'Informante': 'informante', 'Telefone': 'telefone', 'Link / fonte': 'link', 'Coordenadas': 'coordenadas',
    'Conferido pelo avaliador': 'conferido', 'Observações': 'obs'}

def carrega_planilha(caminho):
    """Lê o Banco de Amostras exportado (.xlsx ou .csv) e devolve DataFrame com nomes internos."""
    if str(caminho).lower().endswith('.xlsx'):
        df = pd.read_excel(caminho, sheet_name='Amostras')
    else:
        df = pd.read_csv(caminho)
    df = df.rename(columns=MAPA_COLUNAS)
    df = df[df['id'].notna()].copy()
    for c in ('habilitado', 'conferido'):
        if c in df: df[c] = df[c].map(lambda v: 1 if str(v).strip().upper() in ('TRUE', '1', 'VERDADEIRO', 'SIM') else 0)
    df['evento'] = (df['evento_txt'].astype(str).str.lower() == 'oferta').astype(int)   # Oferta=1, Venda=0
    df['suite'] = (pd.to_numeric(df['qtd_suites'], errors='coerce').fillna(0) > 0).astype(int)
    if df['valor_unitario'].isna().any():
        df['valor_unitario'] = df['valor_total'] / df['area_privativa']
    return df

def item3_automatico(df):
    """Item 3 da Tabela 1: grau III só se todos os dados usados foram conferidos pelo avaliador (com foto)."""
    usados = df[df['habilitado'] == 1]
    return 3 if 'conferido' in usados and usados['conferido'].all() else 2


# ---------------------------------------------------------------- gráficos do Anexo II
def graficos(r, cfg, pasta='.'):
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    ty_inv = TY[cfg['dependente']['transf']][1]
    f = r['fit']; obs = r['df'][cfg['dependente']['coluna']].astype(float).values
    est = np.array([ty_inv(v) for v in f['yhat']])
    cor = '#2a5d8f'
    fig, ax = plt.subplots(figsize=(6.4, 4.6), dpi=150)
    ax.scatter(est, obs, s=22, color=cor, alpha=.85)
    lo, hi = min(obs.min(), est.min()) * .95, max(obs.max(), est.max()) * 1.05
    ax.plot([lo, hi], [lo, hi], color='#999', lw=1, ls='--')
    ax.set_xlim(lo, hi); ax.set_ylim(lo, hi)
    ax.set_xlabel('Valor unitário estimado (R$/m²)'); ax.set_ylabel('Valor unitário observado (R$/m²)')
    ax.set_title('Aderência: observado × estimado', loc='left', fontsize=11)
    for s in ('top', 'right'): ax.spines[s].set_visible(False)
    fig.tight_layout(); p1 = f'{pasta}/aderencia.png'; fig.savefig(p1); plt.close(fig)
    fig, ax = plt.subplots(figsize=(6.4, 4.0), dpi=150)
    ax.scatter(est, r['z'], s=22, color=cor, alpha=.85)
    ax.set_ylim(-3, 3)
    for v, c in ((0, '#999'), (2, '#c0392b'), (-2, '#c0392b')): ax.axhline(v, color=c, lw=1, ls='--' if v else '-')
    ax.set_xlabel('Valor unitário estimado (R$/m²)'); ax.set_ylabel('Resíduo padronizado')
    ax.set_title('Resíduos padronizados × valores estimados', loc='left', fontsize=11)
    for s in ('top', 'right'): ax.spines[s].set_visible(False)
    fig.tight_layout(); p2 = f'{pasta}/residuos.png'; fig.savefig(p2); plt.close(fig)
    return p1, p2


# =====================================================================================================
# A partir daqui: camada de integração (versão 1.1.0). Não altera o cálculo nem o enquadramento acima.
# =====================================================================================================
import hashlib, os, re
from datetime import datetime, timezone
from pathlib import Path

MOTOR_VERSAO = '1.6.0'
MOTOR_BASE = 'pacote claude.ai 27/11/2026 (md5 20a560fa5cd0690afb52afcdf76d3e33) = 1.0.0'
ESQUEMA_RESULTADO = 'laudo-nbr14653/resultado'
ESQUEMA_RESULTADO_VERSAO = '1.5'   # 1.1: + micronumerosidade; 1.2: + lognormal; 1.3: + identificacao_dados; 1.4: + saneamento; 1.5: + resultado_final
RAIZ_PROJETO = Path(__file__).resolve().parent.parent
PERFIS = ('caixa', 'reforma_tributaria', 'particular')

# transformações que exigem domínio restrito: nome -> (condição, descrição)
_DOMINIO = {
    'ln': (lambda v: v > 0, 'valores > 0'),
    'sqrt': (lambda v: v > 0, 'valores > 0'),
    'inv': (lambda v: v != 0, 'valores diferentes de zero'),
}
_DOMINIO_T = {'1/x': 'inv', 'ln(x)': 'ln', '√x': 'sqrt', '1/x²': 'inv', '1/√x': 'sqrt'}
_DOMINIO_TY = {'1/y': 'inv', 'ln(y)': 'ln', '√y': 'sqrt', '1/y²': 'inv', '1/√y': 'sqrt'}


class ErroMotor(ValueError):
    """Erro de entrada do motor. `erros` traz a lista de problemas encontrados."""
    def __init__(self, mensagem, erros=None):
        self.erros = list(erros or [mensagem])
        super().__init__(mensagem if not erros else mensagem + '\n  - ' + '\n  - '.join(self.erros))


class ErroConfiguracao(ErroMotor):
    pass


class ErroAmostras(ErroMotor):
    pass


# ---------------------------------------------------------------- leitura e validação da configuração
def _rejeita_constante(nome):
    raise ErroConfiguracao(f'Valor não finito "{nome}" no JSON da configuração.')


def carrega_config(caminho):
    """Lê o config.json; rejeita NaN/Infinity e JSON inválido com mensagem clara."""
    caminho = Path(caminho)
    if not caminho.is_file():
        raise ErroConfiguracao(f'Arquivo de configuração não encontrado: {caminho}')
    try:
        with open(caminho, encoding='utf-8') as fh:
            return json.load(fh, parse_constant=_rejeita_constante)
    except json.JSONDecodeError as e:
        raise ErroConfiguracao(f'JSON inválido em {caminho}: linha {e.lineno}, coluna {e.colno}: {e.msg}')


def _numero_finito(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def validar_config(cfg):
    """Valida o esquema da configuração. Lança ErroConfiguracao com todos os problemas.
    Devolve lista de avisos (chaves desconhecidas etc.), que não impedem a execução."""
    E, avisos = [], []
    if not isinstance(cfg, dict):
        raise ErroConfiguracao('A configuração deve ser um objeto JSON.')
    conhecidas = {'titulo', 'amostras', 'coluna_habilitado', 'dependente', 'coluna_area_unitario', 'variaveis',
                  'avaliando', 'item1_caracterizacao', 'item3_identificacao', 'perfil', 'colunas_identificacao'}
    for k in sorted(set(cfg) - conhecidas):
        avisos.append(f'Chave desconhecida ignorada na configuração: "{k}".')

    if not isinstance(cfg.get('amostras'), str) or not cfg['amostras'].strip():
        E.append('"amostras" é obrigatório e deve ser o caminho (texto) do CSV/XLSX de amostras.')
    if 'titulo' in cfg and not isinstance(cfg['titulo'], str):
        E.append('"titulo" deve ser texto.')
    for k in ('coluna_habilitado', 'coluna_area_unitario'):
        if k in cfg and (not isinstance(cfg[k], str) or not cfg[k]):
            E.append(f'"{k}" deve ser o nome (texto) de uma coluna.')
    if 'item1_caracterizacao' in cfg and (isinstance(cfg['item1_caracterizacao'], bool) or cfg['item1_caracterizacao'] not in (1, 2, 3)):
        E.append('"item1_caracterizacao" deve ser 1, 2 ou 3 (pontos da Tabela 1).')
    if 'item3_identificacao' in cfg and cfg['item3_identificacao'] != 'auto' and \
       (isinstance(cfg['item3_identificacao'], bool) or cfg['item3_identificacao'] not in (1, 2, 3)):
        E.append('"item3_identificacao" deve ser 1, 2, 3 ou "auto" (pela evidência das colunas conferido/foto).')
    ci = cfg.get('colunas_identificacao', {})
    if not isinstance(ci, dict) or any(k not in ('endereco', 'numero', 'fonte', 'conferido', 'foto') for k in ci) or \
       any(not (isinstance(v, str) or (isinstance(v, list) and all(isinstance(x, str) for x in v))) for v in ci.values()):
        E.append('"colunas_identificacao" deve ser um objeto com chaves endereco, numero, fonte, conferido, foto '
                 '(nomes de coluna; "fonte" pode ser lista).')
    if 'perfil' in cfg and cfg['perfil'] not in PERFIS:
        E.append(f'"perfil" deve ser um de {", ".join(PERFIS)}.')

    dep = cfg.get('dependente')
    if not isinstance(dep, dict):
        E.append('"dependente" é obrigatório e deve ser um objeto {nome, coluna, transf, unitario?}.')
        dep = {}
    else:
        for k in ('nome', 'coluna'):
            if not isinstance(dep.get(k), str) or not dep.get(k):
                E.append(f'"dependente.{k}" é obrigatório (texto).')
        if dep.get('transf') not in TY:
            E.append(f'"dependente.transf" inválida: {dep.get("transf")!r}. Use uma de: {", ".join(TY)}.')
        if 'unitario' in dep and not isinstance(dep['unitario'], bool):
            E.append('"dependente.unitario" deve ser true ou false.')

    vs = cfg.get('variaveis')
    if not isinstance(vs, list) or not vs:
        E.append('"variaveis" é obrigatório e deve ser uma lista não vazia.')
        vs = []
    colunas = []
    for i, v in enumerate(vs):
        ref = f'variaveis[{i}]'
        if not isinstance(v, dict):
            E.append(f'{ref} deve ser um objeto.'); continue
        ref = f'{ref} ({v.get("nome", "?")})'
        for k in ('nome', 'coluna'):
            if not isinstance(v.get(k), str) or not v.get(k):
                E.append(f'{ref}: "{k}" é obrigatório (texto).')
        if v.get('transf') not in T:
            E.append(f'{ref}: "transf" inválida: {v.get("transf")!r}. Use uma de: {", ".join(T)}.')
        if 'dicotomica' in v and not isinstance(v['dicotomica'], bool):
            E.append(f'{ref}: "dicotomica" deve ser true ou false.')
        if 'codigo_alocado' in v and not isinstance(v['codigo_alocado'], bool):
            E.append(f'{ref}: "codigo_alocado" deve ser true ou false.')
        if v.get('codigo_alocado') and v.get('dicotomica'):
            E.append(f'{ref}: a variável não pode ser dicotômica e código alocado ao mesmo tempo.')
        if v.get('dicotomica') and v.get('transf') not in DICOT_OK:
            E.append(f'{ref}: variável dicotômica só pode usar a forma direta "x".')
        if v.get('sinal_esperado') not in (None, '+', '-'):
            E.append(f'{ref}: "sinal_esperado" deve ser "+", "-" ou ausente.')
        if isinstance(v.get('coluna'), str):
            if v['coluna'] in colunas:
                E.append(f'{ref}: coluna "{v["coluna"]}" repetida em mais de uma variável.')
            colunas.append(v['coluna'])
        if v.get('coluna') == dep.get('coluna'):
            E.append(f'{ref}: a variável independente não pode ser a própria dependente.')

    av = cfg.get('avaliando')
    if not isinstance(av, dict):
        E.append('"avaliando" é obrigatório e deve ser um objeto {coluna: valor}.')
        av = {}
    for v in vs:
        if not isinstance(v, dict) or not isinstance(v.get('coluna'), str):
            continue
        c = v['coluna']
        if c not in av:
            E.append(f'avaliando: falta o valor de "{c}" ({v.get("nome", "")}).'); continue
        val = av[c]
        if not _numero_finito(val):
            E.append(f'avaliando.{c}: deve ser número finito (recebido {val!r}).'); continue
        if v.get('codigo_alocado') and float(val) != int(val):
            E.append(f'avaliando.{c}: código alocado deve ser inteiro (recebido {val}).')
        if v.get('dicotomica') and val not in (0, 1):
            E.append(f'avaliando.{c}: variável dicotômica deve ser 0 ou 1 (recebido {val}).')
        dom = _DOMINIO_T.get(v.get('transf'))
        if dom and not _DOMINIO[dom][0](val):
            E.append(f'avaliando.{c}: a transformação {v["transf"]} exige {_DOMINIO[dom][1]} (recebido {val}).')
    if dep.get('unitario', True):
        ca = cfg.get('coluna_area_unitario', 'area_privativa')
        if ca not in av:
            E.append(f'avaliando: falta a área "{ca}" usada para multiplicar o valor unitário '
                     f'(defina "coluna_area_unitario" ou inclua "{ca}" no avaliando).')
        elif not _numero_finito(av[ca]) or av[ca] <= 0:
            E.append(f'avaliando.{ca}: área deve ser número finito > 0 (recebido {av[ca]!r}).')
    for c, val in av.items():
        if isinstance(val, float) and not math.isfinite(val):
            E.append(f'avaliando.{c}: valor não finito.')
    if E:
        raise ErroConfiguracao('Configuração inválida:', E)
    return avisos


def validar_amostras(cfg, df):
    """Confere colunas e valores das amostras habilitadas. Lança ErroAmostras."""
    E = []
    hab = cfg.get('coluna_habilitado', 'habilitado')
    dep = cfg['dependente']
    obrig = [hab, 'id', dep['coluna']] + [v['coluna'] for v in cfg['variaveis']]
    faltam = [c for c in dict.fromkeys(obrig) if c not in df.columns]
    if faltam:
        raise ErroAmostras('Colunas ausentes no arquivo de amostras:', [f'"{c}"' for c in faltam])
    h = pd.to_numeric(df[hab], errors='coerce')
    ruins = df.loc[~h.isin([0, 1]), 'id'].tolist()
    if ruins:
        E.append(f'Coluna "{hab}" deve ter só 0 ou 1; valores inválidos nos ids {ruins[:10]}.')
    usados = df[h == 1]
    if usados['id'].duplicated().any():
        E.append(f'Ids repetidos entre os dados habilitados: {usados.loc[usados["id"].duplicated(), "id"].tolist()[:10]}.')
    codigos = {(v['coluna'], v['transf']) for v in cfg['variaveis'] if v.get('codigo_alocado')}
    checar = [(dep['coluna'], _DOMINIO_TY.get(dep['transf']), dep['transf'], False)] + \
             [(v['coluna'], _DOMINIO_T.get(v['transf']), v['transf'], bool(v.get('dicotomica'))) for v in cfg['variaveis']]
    for col, dom, tr, dic in checar:
        x = pd.to_numeric(usados[col], errors='coerce')
        nf = usados.loc[~np.isfinite(x.astype(float)), 'id'].tolist()
        if nf:
            E.append(f'Coluna "{col}": valor ausente, não numérico ou não finito nos dados habilitados (ids {nf[:10]}).')
            continue
        if dom:
            fora = usados.loc[~x.map(_DOMINIO[dom][0]), 'id'].tolist()
            if fora:
                E.append(f'Coluna "{col}": a transformação {tr} exige {_DOMINIO[dom][1]} (ids {fora[:10]}).')
        if dic:
            fora = usados.loc[~x.isin([0, 1]), 'id'].tolist()
            if fora:
                E.append(f'Coluna "{col}": variável dicotômica com valores diferentes de 0/1 (ids {fora[:10]}).')
            elif x.nunique() < 2:
                E.append(f'Coluna "{col}": variável dicotômica constante entre os dados habilitados.')
        if (col, tr) in codigos:
            fora = usados.loc[x != x.round(), 'id'].tolist()
            if fora:
                E.append(f'Coluna "{col}": código alocado deve ser inteiro (ids {fora[:10]}).')
    p = len(cfg['variaveis']) + 1
    if len(usados) <= p:
        E.append(f'Dados habilitados insuficientes: {len(usados)} para {p} parâmetros (é preciso n > k+1).')
    if E:
        raise ErroAmostras('Amostras inválidas:', E)
    X = monta_X(usados.reset_index(drop=True), cfg['variaveis'])
    esc = np.abs(X).max(axis=0); esc[esc == 0] = 1.0
    if np.linalg.matrix_rank(X / esc) < X.shape[1]:
        raise ErroAmostras('Matriz do modelo singular: há variável constante ou combinação linear exata de outras.')


# ---------------------------------------------------------------- resolução do caminho das amostras
def resolve_amostras(cfg, config_path=None, raiz=RAIZ_PROJETO):
    """Resolve "amostras" do config. Precedência (docs/API_MOTOR.md):
      1. caminho absoluto: usado como está;
      2. relativo à pasta do próprio config (padrão dos configs em Laudos/<trabalho>/);
      3. relativo à raiz do projeto (compatibilidade com 02_Configs/, que apontam para 03_Amostras/...).
    O diretório de execução (cwd) não é consultado. Se 2 e 3 existirem e forem arquivos diferentes, é erro
    de ambiguidade. Devolve (Path, origem) com origem em {'absoluto', 'pasta_do_config', 'raiz_do_projeto'}."""
    a = cfg['amostras']
    p = Path(a).expanduser()
    if p.is_absolute():
        if not p.is_file():
            raise ErroAmostras(f'Arquivo de amostras não encontrado: {p}')
        return p, 'absoluto'
    cands = []
    if config_path is not None:
        cands.append((Path(config_path).resolve().parent / p, 'pasta_do_config'))
    if raiz is not None:
        cands.append((Path(raiz).resolve() / p, 'raiz_do_projeto'))
    existentes = []
    for c, origem in cands:
        if c.is_file() and not any(c.resolve() == e.resolve() for e, _ in existentes):
            existentes.append((c, origem))
    if not existentes:
        tentados = '\n'.join(f'  - {c} ({o})' for c, o in cands) or '  (nenhuma base: informe config_path ou raiz)'
        raise ErroAmostras(f'Arquivo de amostras "{a}" não encontrado. Caminhos tentados:\n{tentados}')
    if len(existentes) > 1:
        lista = '\n'.join(f'  - {c} ({o})' for c, o in existentes)
        raise ErroAmostras(f'Caminho de amostras ambíguo "{a}": existe em mais de um local:\n{lista}\n'
                           'Use um caminho absoluto ou ajuste "amostras" no config.')
    return existentes[0]


def carrega_amostras(caminho):
    caminho = Path(caminho)
    try:
        return carrega_planilha(caminho) if caminho.suffix.lower() == '.xlsx' else pd.read_csv(caminho)
    except ErroMotor:
        raise
    except Exception as e:
        raise ErroAmostras(f'Não foi possível ler as amostras em {caminho}: {e}')


def _sha256(caminho):
    h = hashlib.sha256()
    with open(caminho, 'rb') as fh:
        for bloco in iter(lambda: fh.read(1 << 16), b''):
            h.update(bloco)
    return h.hexdigest()


# ---------------------------------------------------------------- micronumerosidade (Anexo A)
def limite_micronumerosidade(n):
    """Mínimo de dados por característica de dicotômica/código (Anexo A da NBR 14653-2:2011, conferido)."""
    if n <= 30:
        return 3.0, 'ni ≥ 3 (n ≤ 30)'
    if n <= 100:
        return 0.10 * n, 'ni ≥ 10% de n (30 < n ≤ 100)'
    return 10.0, 'ni ≥ 10 (n > 100)'


def micronumerosidade(cfg, usados):
    """Verifica o Anexo A nos dados efetivamente usados: n ≥ 3(k+1) e, para cada característica de variável
    dicotômica (0 e 1) ou de código alocado (cada valor observado), ni ≥ limite. Não altera o enquadramento."""
    n, k = len(usados), len(cfg['variaveis'])
    lim, regra = limite_micronumerosidade(n)
    out = []
    for v in cfg['variaveis']:
        if not (v.get('dicotomica') or v.get('codigo_alocado')):
            continue
        cont = pd.to_numeric(usados[v['coluna']]).value_counts()
        valores = [0, 1] if v.get('dicotomica') else sorted(cont.index)
        classes = [{'valor': _num(c), 'n': int(cont.get(c, 0)), 'atende': bool(cont.get(c, 0) >= lim - 1e-9)} for c in valores]
        out.append({'variavel': v['nome'], 'coluna': v['coluna'],
                    'tipo': 'dicotomica' if v.get('dicotomica') else 'codigo_alocado',
                    'classes': classes, 'atende': all(c['atende'] for c in classes)})
    geral = n >= 3 * (k + 1)
    return {'referencia': 'NBR 14653-2:2011, Anexo A', 'n': n, 'k': k, 'n_minimo_geral': 3 * (k + 1),
            'atende_n_minimo_geral': geral, 'limite_por_classe': lim, 'regra_por_classe': regra,
            'variaveis': out, 'atende': geral and all(x['atende'] for x in out),
            'efeito_no_enquadramento': 'não aplicado: o motor alerta, mas não altera pontos nem graus'}


def _num(v):
    v = float(v)
    return int(v) if v.is_integer() else v


# ---------------------------------------------------------------- identificação dos dados (9.2.1.1 e item 3)
COLS_ENDERECO = ('endereco', 'endereço', 'rua', 'logradouro')
COLS_NUMERO = ('numero', 'número', 'num', 'nº', 'n°')
COLS_FONTE = ('link', 'url', 'href', 'fonte', 'informante', 'adv', 'anunciante', 'imobiliaria', 'telefone')


def _vazio(v):
    return v is None or (isinstance(v, float) and math.isnan(v)) or str(v).strip().lower() in ('', 'nan', 'none', '-', 's/n', 'sn')


def _numero_valido(v):
    """Número de imóvel: 1 a 6 dígitos (opcional letra), diferente de zero. '(altura 300)' não vale."""
    if _vazio(v):
        return False
    t = str(v).strip().rstrip(',;.').strip()
    if re.fullmatch(r'\d+\.0', t):
        t = t[:-2]
    m = re.fullmatch(r'(\d{1,6})\s*[A-Za-z]?', t)
    return bool(m) and int(m.group(1)) > 0


def _numero_no_endereco(end):
    if _vazio(end) or 'altura' in str(end).lower():
        return None
    # só após vírgula ou "nº": evita tomar como número o de ruas como "Rua 7" ou "Av. 10 de Maio"
    m = re.search(r'(?:,|\bn\s*[º°o.])\s*(\d{1,6}[A-Za-z]?)\s*$', str(end).strip(), re.I)
    return m.group(1) if m else None


def identificacao_dados(cfg, usados):
    """Grau III (9.2.1.1) exige endereço completo (rua e número) e fonte de todos os dados usados. Verifica nas
    colunas declaradas em "colunas_identificacao" ou reconhecidas pelo nome. Não altera o enquadramento."""
    ci = cfg.get('colunas_identificacao', {})
    low = {c.lower(): c for c in usados.columns}
    def acha(chave, padrao):
        if chave in ci:
            v = ci[chave]
            return [x for x in (v if isinstance(v, list) else [v]) if x in usados.columns]
        return [low[c] for c in padrao if c in low]
    c_end, c_num, c_fon = acha('endereco', COLS_ENDERECO)[:1], acha('numero', COLS_NUMERO)[:1], acha('fonte', COLS_FONTE)
    if not c_end:
        return {'verificavel': False, 'motivo': 'sem coluna de endereço nas amostras', 'atende_grau_iii': None}
    sem_end, sem_num, sem_fon = [], [], []
    for _, x in usados.iterrows():
        i = str(x['id'])
        if _vazio(x[c_end[0]]):
            sem_end.append(i); continue
        num = x[c_num[0]] if c_num else _numero_no_endereco(x[c_end[0]])
        if c_num and not _numero_valido(num) and _numero_no_endereco(x[c_end[0]]):
            num = _numero_no_endereco(x[c_end[0]])
        if not _numero_valido(num) or 'altura' in str(x[c_end[0]]).lower():
            sem_num.append(i)
        if c_fon and all(_vazio(x[c]) for c in c_fon):
            sem_fon.append(i)
    return {'verificavel': True, 'referencia': 'NBR 14653-2:2011, 9.2.1.1 (grau III)',
            'colunas': {'endereco': c_end[0], 'numero': c_num[0] if c_num else '(no endereço)', 'fonte': c_fon},
            'fonte_verificada': bool(c_fon), 'n': int(len(usados)), 'sem_endereco': sem_end, 'sem_numero': sem_num,
            'sem_fonte': sem_fon if c_fon else None,
            'atende_grau_iii': not sem_end and not sem_num and bool(c_fon) and not sem_fon,
            'efeito_no_enquadramento': 'não aplicado: o motor alerta, mas não altera pontos nem graus'}


def item3_evidencia(cfg, usados):
    """Item 3 pela evidência: 3 só se TODOS os dados usados têm conferido = 1 (e foto = 1, se houver a coluna);
    senão 2. None quando não há coluna de conferência."""
    ci = cfg.get('colunas_identificacao', {})
    c_conf = ci.get('conferido', 'conferido'); c_foto = ci.get('foto', 'foto')
    if c_conf not in usados.columns:
        return None
    sim = lambda v: str(v).strip().upper() in ('1', '1.0', 'TRUE', 'SIM', 'VERDADEIRO')
    ok = usados[c_conf].map(sim)
    if c_foto in usados.columns:
        ok &= usados[c_foto].map(sim)
    return 3 if bool(ok.all()) else 2


def prepara_config(cfg, df_all):
    """Resolve "item3_identificacao": "auto" pela evidência. Devolve (cfg pronto para avaliar, origem do item 3)."""
    if cfg.get('item3_identificacao') != 'auto':
        return cfg, 'configuracao'
    hab = cfg.get('coluna_habilitado', 'habilitado')
    usados = df_all[pd.to_numeric(df_all[hab], errors='coerce') == 1]
    ev = item3_evidencia(cfg, usados)
    return dict(cfg, item3_identificacao=ev if ev is not None else 2), ('evidencia' if ev is not None else 'auto_sem_evidencia')


# ---------------------------------------------------------------- estimativas na escala original para ln(y)
def estimativas_lognormal(r, cfg):
    """Com dependente ln(y), y é lognormal: mediana = exp(ẑ) (= tendência central do motor), moda = exp(ẑ − s²),
    média = exp(ẑ + s²/2). Os limites do IC 80% e da predição seguem os mesmos fatores. O SisDEA 1.60 publica a MODA
    como valor oficial ("Valores da Moda") — conferido em relatórios reais. Devolve None se a dependente não for ln(y)."""
    if cfg['dependente']['transf'] != 'ln(y)':
        return None
    s2 = r['fit']['s'] ** 2
    fm, fa = math.exp(-s2), math.exp(s2 / 2)
    u, t = r['unit'], r['total']
    area = t['central'] / u['central'] if u['central'] else 1.0
    def bloco(base_c, ic_min, ic_max, pr_min, pr_max):
        return {'moda': {'central': base_c * fm, 'ic80_min': ic_min * fm, 'ic80_max': ic_max * fm,
                         'predicao80_min': pr_min * fm, 'predicao80_max': pr_max * fm},
                'mediana': {'central': base_c, 'ic80_min': ic_min, 'ic80_max': ic_max},
                'media': {'central': base_c * fa, 'ic80_min': ic_min * fa, 'ic80_max': ic_max * fa}}
    return {'s2': s2, 'fator_moda': fm, 'fator_media': fa,
            'unitario': bloco(u['central'], u['ic_min'], u['ic_max'], u['pred_min'], u['pred_max']),
            'total': bloco(t['central'], t['ic_min'], t['ic_max'], u['pred_min'] * area, u['pred_max'] * area),
            'observacao': 'Mediana = tendência central adotada pelo motor. Moda = valor oficial do SisDEA 1.60.'}


# ---------------------------------------------------------------- saneamento assistido
def _resumo_passo(r, cfg):
    t = r['total']['central'] if cfg['dependente'].get('unitario', True) else r['unit']['central']
    ln = estimativas_lognormal(r, cfg)
    return {'n': int(r['n']), 'valor_total_central': _f(t), 'valor_unitario_central': _f(r['unit']['central']),
            'valor_total_moda_ln': _f(ln['total']['moda']['central']) if ln else None,
            'r2': _f(r['fit']['r2']), 'r2_ajustado': _f(r['fit']['r2a']), 'amplitude_pct': _f(r['amplitude_pct']),
            'pontos': {str(k): int(v) for k, v in r['pontos'].items()}, 'grau_fundamentacao': r['grau_fund'],
            'grau_precisao': r['grau_prec'], 'outliers_ids': [str(i) for i in r['outliers']]}


def saneamento(cfg, df_all, rodadas=2, limite=2.0):
    """Saneamento ASSISTIDO por resíduo padronizado (regra do projeto: até 2 rodadas, um dado por vez, sempre o de maior
    |resíduo/DP| acima do limite). Não altera a base nem o config: só simula e mostra, para cada passo, o valor com e
    sem o dado, R², graus e distância de Cook. A exclusão continua decisão do avaliador, com justificativa técnica."""
    hab = cfg.get('coluna_habilitado', 'habilitado')
    base = df_all.copy()
    r0 = avaliar(cfg, base)
    passos, atual, r_atual, excluidos = [], base, r0, []
    for k in range(1, rodadas + 1):
        z = np.abs(r_atual['z'])
        if not len(z) or z.max() <= limite:
            break
        j = int(np.argmax(z)); dado = r_atual['df'].iloc[j]; did = dado['id']
        prox = atual.copy()
        prox.loc[prox['id'] == did, hab] = 0
        try:
            validar_amostras(cfg, prox)
            r_novo = avaliar(cfg, prox)
        except ErroMotor as e:
            passos.append({'rodada': k, 'id': str(did), 'interrompido': True, 'motivo': str(e).split('\n')[0]})
            break
        antes, depois = _resumo_passo(r_atual, cfg), _resumo_passo(r_novo, cfg)
        dv = (depois['valor_total_central'] / antes['valor_total_central'] - 1) * 100
        ordem = ('Sem enquadramento', 'I', 'II', 'III')
        sobe = ordem.index(depois['grau_fundamentacao']) > ordem.index(antes['grau_fundamentacao']) or \
               ordem.index(depois['grau_precisao']) > ordem.index(antes['grau_precisao'])
        passos.append({'rodada': k, 'id': str(did), 'residuo_padronizado': _f(r_atual['z'][j]), 'cook': _f(r_atual['fit']['cook'][j]),
                       'observado': _f(dado[cfg['dependente']['coluna']]), 'antes': antes, 'depois': depois,
                       'variacao_valor_pct': _f(dv), 'sobe_grau': bool(sobe)})
        excluidos.append(str(did)); atual, r_atual = prox, r_novo
    # influência de cada outlier do modelo original (retirado sozinho)
    influencia = []
    for i in r0['outliers']:
        x = base.copy(); x.loc[x['id'] == i, hab] = 0
        try:
            validar_amostras(cfg, x); ri = avaliar(cfg, x)
        except ErroMotor:
            continue
        a, d = _resumo_passo(r0, cfg), _resumo_passo(ri, cfg)
        j = list(r0['df']['id']).index(i)
        influencia.append({'id': str(i), 'residuo_padronizado': _f(r0['z'][j]), 'cook': _f(r0['fit']['cook'][j]),
                           'valor_sem_o_dado': d['valor_total_central'],
                           'variacao_valor_pct': _f((d['valor_total_central'] / a['valor_total_central'] - 1) * 100),
                           'grau_sem_o_dado': [d['grau_fundamentacao'], d['grau_precisao']]})
    avisos = ['Sugestão estatística: excluir só com justificativa técnica do próprio dado (erro de cadastro, imóvel atípico, '
              'oferta fora de mercado etc.), registrada no laudo com o valor com e sem o dado.']
    if any(p.get('sobe_grau') for p in passos):
        avisos.append('Atenção: alguma exclusão sugerida SOBE o grau. Nunca excluir dado só para subir o grau (regra 8): '
                      'a justificativa tem de ser do dado, não do resultado.')
    return {'criterio': f'|resíduo padronizado| > {limite:g}; um dado por vez; no máximo {rodadas} rodadas',
            'original': _resumo_passo(r0, cfg), 'passos': passos, 'excluidos_sugeridos': excluidos,
            'final': _resumo_passo(r_atual, cfg), 'influencia_outliers_originais': influencia,
            'restam_outliers': [str(i) for i in r_atual['outliers']], 'avisos': avisos,
            'aplicado': False}


def saneamento_txt(sn):
    L = [f"\nSANEAMENTO ASSISTIDO ({sn['criterio']}) — só sugestão, nada foi alterado"]
    o = sn['original']
    L.append(f"  Original: n={o['n']}  total R$ {fmt(o['valor_total_central'])}  R²={o['r2']:.4f}  "
             f"graus {o['grau_fundamentacao']}/{o['grau_precisao']}  outliers {o['outliers_ids']}")
    if not sn['passos']:
        L.append('  Nenhum dado com resíduo acima do limite: nada a sugerir.')
    for p in sn['passos']:
        if p.get('interrompido'):
            L.append(f"  Rodada {p['rodada']}: retirar o dado {p['id']} inviabiliza o modelo ({p['motivo']})."); continue
        d = p['depois']
        L.append(f"  Rodada {p['rodada']}: dado {p['id']} (resíduo/DP {p['residuo_padronizado']:+.2f}, Cook {p['cook']:.3f}) -> "
                 f"total R$ {fmt(d['valor_total_central'])} ({p['variacao_valor_pct']:+.2f}%)  R²={d['r2']:.4f}  "
                 f"graus {d['grau_fundamentacao']}/{d['grau_precisao']}" + ('  [SOBE O GRAU]' if p['sobe_grau'] else ''))
    if sn['influencia_outliers_originais']:
        L.append('  Retirando cada outlier original sozinho:')
        for x in sn['influencia_outliers_originais']:
            L.append(f"    dado {x['id']}: total R$ {fmt(x['valor_sem_o_dado'])} ({x['variacao_valor_pct']:+.2f}%), "
                     f"graus {x['grau_sem_o_dado'][0]}/{x['grau_sem_o_dado'][1]}")
    for a in sn['avisos']:
        L.append('  • ' + a)
    return '\n'.join(L)


# ---------------------------------------------------------------- resultado final (arredondamento e extenso)
def _apresentacao():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import apresentacao
    return apresentacao


def resultado_final(r, cfg):
    """Valor final para o laudo: base (tendência central do motor; em perfil Caixa com ln(y), a moda do SisDEA),
    arredondada a 3 algarismos significativos (limite de 1% conferido) e por extenso. Não substitui a decisão
    do avaliador: a base adotada fica declarada em 'base'."""
    ap = _apresentacao()
    unitario = cfg['dependente'].get('unitario', True)
    ln = estimativas_lognormal(r, cfg)
    if ln and cfg.get('perfil') == 'caixa':
        base, origem = ln['total']['moda']['central'], 'moda exp(ẑ − s²) — critério do SisDEA (perfil Caixa)'
    else:
        base = r['total']['central'] if unitario else r['unit']['central']
        origem = 'tendência central do motor g⁻¹(x₀ᵀb)' + (' (mediana; moda × mediana pendente fora da Caixa)' if ln else '')
    a = ap.arredonda(base)
    area = (r['total']['central'] / r['unit']['central']) if unitario and r['unit']['central'] else None
    return {'base': origem, 'valor_calculado': _f(base), 'valor_arredondado': _f(a['arredondado']),
            'diferenca_arredondamento_pct': _f(a['diferenca_pct']), 'dentro_do_limite': bool(a['dentro_do_limite']),
            'regra_arredondamento': a['regra'], 'extenso': ap.reais_extenso(a['arredondado']),
            'unitario_equivalente': _f(a['arredondado'] / area) if area else None,
            'texto': f"R$ {ap.fmt_br(a['arredondado'])} ({ap.reais_extenso(a['arredondado'])})",
            'grau_fundamentacao': r['grau_fund'], 'grau_precisao': r['grau_prec']}


def resultado_final_txt(rf, eq):
    return '\n'.join([
        '', 'RESULTADO FINAL (para o laudo)',
        f"  Base: {rf['base']}", f"  Valor calculado: R$ {fmt(rf['valor_calculado'])}",
        f"  Valor final: {rf['texto']}",
        f"  Arredondamento: {rf['diferenca_arredondamento_pct']:+.3f}% "
        f"({'dentro' if rf['dentro_do_limite'] else 'FORA'} do limite de 1% — Parte 1 a conferir)"
        + (f"  | unitário equivalente R$ {fmt(rf['unitario_equivalente'])}/m²" if rf['unitario_equivalente'] else ''),
        f"  Graus: fundamentação {rf['grau_fundamentacao']}, precisão {rf['grau_precisao']}",
        f"  Equação (forma não transformada, A.9): {eq['texto']}"])


# ---------------------------------------------------------------- pendências e perfis
REQUISITOS_PERFIL = {
    'caixa': [
        'Grau mínimo de fundamentação usual nos laudos de garantia: II (conferir na norma interna da Caixa vigente).',
        'O laudo deve passar pelo SisDEA; este motor prepara e confere, não substitui o relatório do SisDEA.',
        'Decisão do engenheiro (28/11/2026): o valor central do laudo Caixa é o do relatório do SisDEA; a estimativa '
        'deste motor serve só para conferência (diferenças pequenas são esperadas com dependente transformada).',
        'Formulários próprios (Ficha de Pesquisa e Laudo de Avaliação), modelo "Simplificado de uso Restrito".',
        'Importador da planilha Caixa (le_planilha_caixa.py) com colunas deslocadas a partir da amostra 17: conferir.',
    ],
    'reforma_tributaria': [
        'Laudo na modalidade completa (regra do projeto).',
        'Comparação com o valor de referência (LC 214/2025, art. 256) e, no redutor, data de referência 31/12/2026 (art. 258).',
        'ART, fotos, memória de cálculo e graus declarados.',
        'Citação do art. 367 a padronizar: Decreto 12.955/2026 × Resolução CGIBS 6/2026.',
        'Rito eletrônico de impugnação (ato conjunto RFB/CGIBS) pendente na última verificação (12/11/2026).',
    ],
    'particular': [
        'Laudo completo; o valor apurado é o de mercado, sem compromisso com valores mínimos contratuais.',
    ],
}


def _alertas_e_pendencias(r, cfg, df_all):
    al, pend = [], []
    for d in r['dicas']:
        al.append(dict(codigo='DICA_GRAU', nivel='aviso', mensagem=d))
    for j, c in enumerate(r['coef'][1:]):
        if c['vif'] is not None and not math.isfinite(c['vif']):
            al.append(dict(codigo='VIF_INFINITO', nivel='aviso', mensagem=f"VIF infinito em {c['variavel']} (colinearidade exata)."))
    pend.append(dict(codigo='ITEM1_DA_CONFIGURACAO', mensagem=f"Item 1 (caracterização do avaliando) = {r['pontos'][1]} veio da "
                     'configuração e não foi verificado pelo motor; exige justificativa do avaliador.'))
    origem3 = cfg.get('_origem_item3', 'configuracao')
    ev3 = item3_evidencia(cfg, r['df'])
    if origem3 == 'evidencia':
        pend.append(dict(codigo='ITEM3_POR_EVIDENCIA', mensagem=f"Item 3 = {r['pontos'][3]} calculado pelas colunas de conferência "
                         '(conferido/foto) declaradas pelo avaliador; manter as fotos e a vistoria documentadas no Anexo I.'))
    else:
        msg3 = (f"Item 3 (identificação dos dados) = {r['pontos'][3]} veio da configuração." if origem3 == 'configuracao' else
                'Item 3 "auto" sem coluna de conferência nas amostras: adotado 2.')
        if ev3 is not None:
            msg3 += f' Pela evidência (conferido/foto), o item 3 seria {ev3}.'
            if r['pontos'][3] > ev3:
                al.append(dict(codigo='ITEM3_ACIMA_DA_EVIDENCIA', nivel='alerta', mensagem=msg3))
        else:
            msg3 += ' Sem coluna "conferido": grau III exige foto e vistoria no local de todos os dados usados.'
        pend.append(dict(codigo='ITEM3_DA_CONFIGURACAO', mensagem=msg3))
    mic = micronumerosidade(cfg, r['df'])
    if not mic['atende']:
        falhas = [f"{x['variavel']} = {c['valor']}: {c['n']} dado(s)" for x in mic['variaveis'] for c in x['classes'] if not c['atende']]
        if not mic['atende_n_minimo_geral']:
            falhas.insert(0, f"n = {mic['n']} < 3(k+1) = {mic['n_minimo_geral']}")
        lim = f"{mic['limite_por_classe']:.1f}".replace('.', ',')
        al.append(dict(codigo='MICRONUMEROSIDADE_NAO_ATENDIDA', nivel='alerta', mensagem=
                       f"O modelo não atende à micronumerosidade do Anexo A ({mic['regra_por_classe']}; mínimo {lim} "
                       f"com n = {mic['n']}): " + '; '.join(falhas) + '. Opções: retirar a variável, coletar mais dados '
                       'na característica ou agrupar características (códigos). O enquadramento informado NÃO considera esta regra.'))
        pend.append(dict(codigo='MICRONUMEROSIDADE_EFEITO_NO_GRAU', mensagem='Micronumerosidade não atendida: confirmar na '
                         'norma o efeito no enquadramento; o motor não altera os pontos (reprodutibilidade histórica).'))
    if not any(v.get('codigo_alocado') for v in cfg['variaveis']):
        pend.append(dict(codigo='CODIGOS_ALOCADOS_NAO_DECLARADOS', mensagem='Nenhuma variável marcada com "codigo_alocado": '
                         'true. Variáveis em escala 1, 2, 3… (padrão, conservação por classe etc.) devem ser marcadas para que a '
                         'micronumerosidade de cada característica seja verificada.'))
    for v in cfg['variaveis']:
        if v.get('codigo_alocado'):
            obs = set(pd.to_numeric(r['df'][v['coluna']]).tolist())
            if float(cfg['avaliando'][v['coluna']]) not in obs:
                al.append(dict(codigo='CODIGO_FORA_DA_AMOSTRA', nivel='alerta', mensagem=f"Código do avaliando em {v['nome']} "
                               f"({cfg['avaliando'][v['coluna']]}) não ocorre nos dados usados: extrapolação de código é vedada (A.6)."))
    idd = identificacao_dados(cfg, r['df'])
    if not idd['verificavel']:
        pend.append(dict(codigo='ENDERECO_COMPLETO_NAO_VERIFICADO', mensagem='Grau III exige rua, número e fonte de todos os dados '
                         f"usados (9.2.1.1); não verificado ({idd['motivo']}). Declare as colunas em \"colunas_identificacao\"."))
    elif not idd['atende_grau_iii']:
        partes = []
        if idd['sem_endereco']: partes.append(f"{len(idd['sem_endereco'])} sem endereço (ids {idd['sem_endereco'][:10]})")
        if idd['sem_numero']: partes.append(f"{len(idd['sem_numero'])} sem número válido (ids {idd['sem_numero'][:10]})")
        if idd['sem_fonte']: partes.append(f"{len(idd['sem_fonte'])} sem fonte (ids {idd['sem_fonte'][:10]})")
        if not idd['fonte_verificada']: partes.append('fonte não verificada (sem coluna de link/informante)')
        msg = f"Endereço completo e fonte (9.2.1.1) — de {idd['n']} dados usados: " + '; '.join(partes) + '.'
        if r['grau_fund'] == 'III':
            al.append(dict(codigo='ENDERECO_INCOMPLETO', nivel='alerta', mensagem=msg + ' Grau III exige endereço completo e '
                           'fonte de TODOS os dados usados; completar ou retirar os dados (documentando). O enquadramento informado '
                           'NÃO considera esta exigência.'))
        else:
            al.append(dict(codigo='ENDERECO_INCOMPLETO', nivel='aviso', mensagem=msg + ' (impede o grau III).'))
    pend.append(dict(codigo='AMOSTRA_HOMOGENEA_NAO_APLICADA', mensagem='Regra da amostra homogênea (9.2.1.6.1) não implementada.'))
    pend.append(dict(codigo='KS_NAO_LILLIEFORS', mensagem='Teste KS com média e DP estimados (p-valor otimista); não é Lilliefors.'))
    pend.append(dict(codigo='ARREDONDAMENTO_A_CONFERIR', mensagem='Valor final arredondado a 3 algarismos significativos '
                     '(prática do projeto) com limite de 1% da NBR 14653-1:2019 — critério da Parte 1 ainda não conferido.'))
    ln = estimativas_lognormal(r, cfg)
    if ln:
        mo = ln['total']['moda']['central'] if cfg['dependente'].get('unitario', True) else ln['unitario']['moda']['central']
        msg = (f"Dependente ln(y): o SisDEA publica a MODA = exp(ẑ − s²), {(1 - ln['fator_moda']) * 100:.2f}% abaixo da mediana "
               f"adotada pelo motor (moda do total: R$ {fmt(ln['total']['moda']['central'])}). Ver estimativa.lognormal.")
        if cfg.get('perfil') == 'caixa':
            al.append(dict(codigo='CAIXA_VALOR_DA_MODA', nivel='alerta', mensagem=msg + ' Perfil Caixa: o valor do laudo é o do SisDEA (moda).'))
        else:
            pend.append(dict(codigo='LN_Y_MODA_X_MEDIANA', mensagem=msg + ' Definir qual estimativa adotar fora da Caixa e declarar no laudo.'))
    elif cfg['dependente']['transf'] != 'y':
        pend.append(dict(codigo='ESTIMATIVA_CENTRAL_DEFINICAO', mensagem='Com dependente transformada, o motor adota '
                         'VC = g⁻¹(x₀ᵀb); o SisDEA reporta a "moda" na escala original (diferença conhecida de 0,03% num caso de '
                         'referência com dependente 1/y). Decisão (28/11/2026): laudos Caixa adotam o valor do SisDEA; nos demais, '
                         'adotar a do motor e declarar no laudo (decisão para os demais perfis ainda pendente).'))
    if any(e['extrapola'] for e in r['extrapolacao']):
        dic = [e['variavel'] for e, v in zip(r['extrapolacao'], cfg['variaveis']) if e['extrapola'] and v.get('dicotomica')]
        al.append(dict(codigo='EXTRAPOLACAO', nivel='aviso', mensagem='Avaliando fora da amplitude amostral em: ' +
                       ', '.join(e['variavel'] for e in r['extrapolacao'] if e['extrapola']) + '.'))
        if dic:
            al.append(dict(codigo='EXTRAPOLACAO_DICOTOMICA', nivel='alerta', mensagem='Dicotômica fora da amostra (' + ', '.join(dic) +
                           '): vedada pela norma (A.5); o enquadramento atual pode não refletir isso (bug 14 do handoff).'))
    if r['grau_fund'] == 'III':
        pend.append(dict(codigo='REQUISITOS_GRAU_III', mensagem='Grau III também exige (9.2.1.1): laudo completo, análise de sinais e '
                         'elasticidades, endereço completo e fonte de todos os dados, valor final = tendência central.'))
    perfil = cfg.get('perfil')
    if perfil:
        for req in REQUISITOS_PERFIL[perfil]:
            pend.append(dict(codigo=f'PERFIL_{perfil.upper()}', mensagem='A conferir: ' + req))
    else:
        pend.append(dict(codigo='PERFIL_NAO_INFORMADO', mensagem='"perfil" não informado (caixa, reforma_tributaria ou particular); '
                         'requisitos específicos da finalidade não listados.'))
    return al, pend


# ---------------------------------------------------------------- saída estruturada
def _json_seguro(o):
    if o is None or isinstance(o, str):
        return o
    if isinstance(o, dict):
        return {k: _json_seguro(v) for k, v in o.items()}
    return _f(o)


def _f(v):
    """float JSON-seguro: não finito -> None."""
    if v is None:
        return None
    v = float(v)
    return v if math.isfinite(v) else None


def resultado_json(r, cfg, meta=None, avisos=None, df_all=None):
    """Monta o dicionário versionado (esquema laudo-nbr14653/resultado 1.0) a partir de `avaliar()`."""
    meta = meta or {}
    f, df = r['fit'], r['df']
    dep = cfg['dependente']; ty_inv = TY[dep['transf']][1]
    unitario = dep.get('unitario', True)
    area = float(cfg['avaliando'][cfg.get('coluna_area_unitario', 'area_privativa')]) if unitario else 1.0
    u = r['unit']
    hab = cfg.get('coluna_habilitado', 'habilitado')
    df_all = df_all if df_all is not None else df
    obs = df[dep['coluna']].astype(float).values
    with np.errstate(all='ignore'):
        est = np.array([ty_inv(v) for v in f['yhat']], dtype=float)
    al, pend = _alertas_e_pendencias(r, cfg, df_all)
    fora = [str(df['id'].iat[i]) for i in np.where(~np.isfinite(est))[0]]
    if fora:
        al.append(dict(codigo='ESTIMADO_FORA_DO_DOMINIO', nivel='alerta', mensagem=f'O modelo não produz valor estimado válido '
                       f'na escala original para os dados {fora} (ŷ fora do domínio da inversa de {dep["transf"]}). '
                       'Avaliar a adequação do modelo e a pertinência desses dados.'))
    for a in avisos or []:
        al.insert(0, dict(codigo='CONFIG_AVISO', nivel='aviso', mensagem=a))
    classes = {}
    for v in cfg['variaveis']:
        if v.get('dicotomica'):
            cont = df[v['coluna']].astype(int).value_counts().to_dict()
            classes[v['coluna']] = {str(k): int(cont.get(k, 0)) for k in (0, 1)}
    return {
        'esquema': ESQUEMA_RESULTADO, 'esquema_versao': ESQUEMA_RESULTADO_VERSAO,
        'motor': {'nome': 'motor_nbr14653', 'versao': MOTOR_VERSAO, 'base': MOTOR_BASE},
        'gerado_em': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'entradas': {
            'titulo': cfg.get('titulo', ''), 'perfil': cfg.get('perfil'),
            'config': {'caminho': meta.get('config_caminho'), 'sha256': meta.get('config_sha256')},
            'amostras': {'declarado': cfg['amostras'], 'caminho': meta.get('amostras_caminho'),
                         'resolucao': meta.get('amostras_resolucao'), 'sha256': meta.get('amostras_sha256')},
        },
        'amostra': {
            'n_total': int(r['n_total']), 'n_efetiva': int(r['n']), 'k': int(r['k']), 'coluna_habilitado': hab,
            'ids_utilizados': [str(i) for i in df['id'].tolist()],
            'ids_desabilitados': [str(i) for i in df_all.loc[pd.to_numeric(df_all[hab], errors='coerce') != 1, 'id'].tolist()],
        },
        'modelo': {
            'dependente': {'nome': dep['nome'], 'coluna': dep['coluna'], 'transformacao': dep['transf'], 'unitario': unitario},
            'variaveis': [{'nome': v['nome'], 'coluna': v['coluna'], 'transformacao': v['transf'],
                           'dicotomica': bool(v.get('dicotomica')), 'sinal_esperado': v.get('sinal_esperado')}
                          for v in cfg['variaveis']],
            'equacao_transformada': r['equacao'], 'graus_liberdade_residuo': int(f['dfe']),
            'equacao_nao_transformada': _apresentacao().equacao_nao_transformada(cfg, [float(x) for x in f['b']]),
        },
        'coeficientes': [{'variavel': c['variavel'], 'transformacao': c['transf'] or None, 'b': _f(c['b']),
                          'erro_padrao': _f(f['se'][i]), 't': _f(c['t']), 'significancia_pct': _f(c['sig']),
                          'vif': _f(c.get('vif')), 'elasticidade_pct': _f(c.get('elasticidade'))}
                         for i, c in enumerate(r['coef'])],
        'diagnosticos': {
            'r': _f(f['r']), 'r2': _f(f['r2']), 'r2_ajustado': _f(f['r2a']), 'F': _f(f['F']),
            'significancia_F_pct': _f(f['sigF'] * 100), 'erro_padrao_regressao': _f(f['s']),
            'normalidade': {'pct_1dp': _f(r['normalidade']['±1']), 'pct_1_64dp': _f(r['normalidade']['±1.64']),
                            'pct_1_96dp': _f(r['normalidade']['±1.96']), 'referencia_pct': [68, 90, 95],
                            'ks_p': _f(r['ks_p']), 'ks_metodo': 'Kolmogorov-Smirnov com média e DP estimados (não Lilliefors)'},
            'outliers_ids': [str(i) for i in r['outliers']], 'criterio_outlier': '|resíduo padronizado| > 2',
            'sinais': r['sinais'],
            'extrapolacao': [{k: (_f(v) if isinstance(v, (float, np.floating)) else (bool(v) if isinstance(v, (bool, np.bool_)) else v))
                              for k, v in e.items()} for e in r['extrapolacao']],
            'classes_dicotomicas': {'contagens': classes, 'homologado': False,
                                    'observacao': 'Mantido por compatibilidade (esquema 1.0); use diagnosticos.micronumerosidade.'},
            'micronumerosidade': micronumerosidade(cfg, df),
            'identificacao_dados': identificacao_dados(cfg, df),
            'por_dado': [{'id': str(df['id'].iat[i]), 'observado': _f(obs[i]), 'estimado': _f(est[i]),
                          'residuo_padronizado': _f(r['z'][i]), 'alavancagem': _f(f['h'][i]), 'cook': _f(f['cook'][i])}
                         for i in range(len(df))],
        },
        'estimativa': {
            'definicao': 'Tendência central VC = g⁻¹(x₀ᵀb), sendo g a transformação da dependente (sem correção de viés).',
            'area_avaliando': area if unitario else None,
            'unitario': {'central': _f(u['central'])}, 'total': {'central': _f(r['total']['central'])},
            'lognormal': _json_seguro(estimativas_lognormal(r, cfg)),
        },
        'intervalo_confianca_80': {
            'definicao': 'IC 80% da média: g⁻¹(ẑ ± t(0,90; n−p)·s·√(x₀ᵀ(XᵀX)⁻¹x₀)); usado no grau de precisão.',
            'unitario': {'min': _f(u['ic_min']), 'max': _f(u['ic_max'])},
            'total': {'min': _f(r['total']['ic_min']), 'max': _f(r['total']['ic_max'])},
            'amplitude_pct': _f(r['amplitude_pct']), 'amplitude_inferior_pct': _f(r['amp_inf']),
            'amplitude_superior_pct': _f(r['amp_sup']),
        },
        'intervalo_predicao_80': {
            'definicao': 'Predição 80%: g⁻¹(ẑ ± t(0,90; n−p)·s·√(1 + x₀ᵀ(XᵀX)⁻¹x₀)). Informativo; não entra no enquadramento.',
            'unitario': {'min': _f(u['pred_min']), 'max': _f(u['pred_max'])},
            'total': {'min': _f(u['pred_min'] * area), 'max': _f(u['pred_max'] * area)},
        },
        'campo_arbitrio': {'faixa_pct': 15, 'unitario': {'min': _f(u['arb_min']), 'max': _f(u['arb_max'])},
                           'total': {'min': _f(r['total']['arb_min']), 'max': _f(r['total']['arb_max'])}},
        'fundamentacao': {
            'referencia': 'NBR 14653-2:2011, Tabelas 1 e 2',
            'itens': {str(i): {'pontos': int(r['pontos'][i]),
                               'origem': ('configuracao' if i == 1 else cfg.get('_origem_item3', 'configuracao') if i == 3
                                          else 'calculado'),
                               'homologado': i not in (1, 3) or (i == 3 and cfg.get('_origem_item3') == 'evidencia')}
                      for i in range(1, 7)},
            'requisitos_grau_iii': {'endereco_e_fonte': identificacao_dados(cfg, df)['atende_grau_iii'],
                                    'item3_evidencia': item3_evidencia(cfg, df), 'considerados_no_grau': False},
            'pontos_total': int(r['pontos_total']), 'grau': r['grau_fund'],
            'micronumerosidade': {'atende': micronumerosidade(cfg, df)['atende'],
                                  'considerada_no_grau': False},
        },
        'precisao': {'referencia': 'NBR 14653-2:2011, Tabela 5', 'amplitude_pct': _f(r['amplitude_pct']), 'grau': r['grau_prec']},
        'resultado_final': resultado_final(r, cfg),
        'alertas': al,
        'pendencias_homologacao': pend,
    }


# ---------------------------------------------------------------- interface Python (para o aplicativo)
def executar(config, *, config_path=None, amostras=None, raiz=RAIZ_PROJETO, busca_modelos=False, sanear=False):
    """Executa a avaliação e devolve o resultado estruturado (dict JSON-serializável, esquema 1.0).

    config       : caminho do config.json (str/Path) ou dict já carregado.
    config_path  : quando `config` é dict, caminho de referência para resolver "amostras" (opcional).
    amostras     : DataFrame de amostras já carregado (opcional; dispensa a resolução do caminho).
    raiz         : raiz do projeto para configs que apontam para 03_Amostras/... (padrão: pasta acima de 01_Motor).
    busca_modelos: se True, inclui as 15 melhores combinações de transformações em 'busca'.
    sanear       : se True, inclui 'saneamento' (sugestão de exclusões por resíduo, sem alterar nada).
    Lança ErroConfiguracao / ErroAmostras (subclasses de ValueError) com mensagens em português."""
    meta = {}
    if isinstance(config, (str, Path)):
        config_path = Path(config)
        cfg = carrega_config(config_path)
        meta.update(config_caminho=str(config_path.resolve()), config_sha256=_sha256(config_path))
    elif isinstance(config, dict):
        cfg = json.loads(json.dumps(config, allow_nan=True), parse_constant=_rejeita_constante)
        if config_path is not None:
            meta['config_caminho'] = str(Path(config_path).resolve())
    else:
        raise ErroConfiguracao('`config` deve ser caminho de arquivo ou dict.')
    avisos = validar_config(cfg)
    if amostras is None:
        caminho, origem = resolve_amostras(cfg, config_path, raiz)
        df_all = carrega_amostras(caminho)
        meta.update(amostras_caminho=str(caminho.resolve()), amostras_resolucao=origem, amostras_sha256=_sha256(caminho))
    else:
        if not isinstance(amostras, pd.DataFrame):
            raise ErroAmostras('`amostras` deve ser um pandas.DataFrame.')
        df_all = amostras
        meta.update(amostras_resolucao='dataframe')
    validar_amostras(cfg, df_all)
    cfg, origem3 = prepara_config(cfg, df_all)
    cfg = dict(cfg, _origem_item3=origem3)
    r = avaliar(cfg, df_all)
    out = resultado_json(r, cfg, meta, avisos, df_all)
    if busca_modelos:
        out['busca'] = [{'todos_regressores_ate_10pct': bool(m[0]), 'r2': _f(m[2]), 'transf_dependente': m[3],
                         'transf_variaveis': list(m[4]), 'max_significancia_pct': _f(m[5]), 'pct_residuos_1_96dp': _f(m[6])}
                        for m in busca(cfg, df_all)]
    if sanear:
        out['saneamento'] = saneamento(cfg, df_all)
    return out


# ---------------------------------------------------------------- linha de comando
USO = '''Uso: python3 01_Motor/motor_nbr14653.py CONFIG.json [--busca] [--final] [--saneamento] [--graficos] [--json] [--saida-json ARQ]
  (sem opções)      relatório em texto, como antes
  --busca           lista as 15 melhores combinações de transformações antes do relatório
  --final          mostra o valor final arredondado, por extenso, e a equação não transformada
  --saneamento      sugere exclusões por resíduo (|z| > 2, um dado por vez, até 2 rodadas), sem alterar nada
  --graficos        grava aderencia.png e residuos.png na pasta do config
  --json            imprime o resultado em JSON (esquema laudo-nbr14653/resultado 1.0) no lugar do texto
  --saida-json ARQ  grava o JSON em ARQ e mantém o relatório em texto na tela'''


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ('-h', '--help'):
        print(USO); return 0 if argv else 2
    cfg_path, opts = argv[0], argv[1:]
    validas = {'--busca', '--final', '--saneamento', '--graficos', '--json', '--saida-json'}
    saida_json = None
    if '--saida-json' in opts:
        i = opts.index('--saida-json')
        if i + 1 >= len(opts):
            print('Erro: --saida-json exige o caminho do arquivo.', file=sys.stderr); return 2
        saida_json = opts.pop(i + 1)
    desconhecidas = [o for o in opts if o not in validas]
    if desconhecidas:
        print(f'Erro: opção desconhecida {desconhecidas}.\n{USO}', file=sys.stderr); return 2
    try:
        cfg = carrega_config(cfg_path)
        avisos = validar_config(cfg)
        caminho, origem = resolve_amostras(cfg, cfg_path)
        df_all = carrega_amostras(caminho)
        validar_amostras(cfg, df_all)
        meta = dict(config_caminho=str(Path(cfg_path).resolve()), config_sha256=_sha256(cfg_path),
                    amostras_caminho=str(caminho.resolve()), amostras_resolucao=origem, amostras_sha256=_sha256(caminho))
        if '--busca' in opts and '--json' not in opts:
            for m in busca(cfg, df_all):
                print(f"{'OK ' if m[0] else '   '}R²={m[2]:.4f} y:{m[3]:<6} {m[4]} maxsig={m[5]:.2f}% norm95={m[6]:.0f}%")
        cfg, origem3 = prepara_config(cfg, df_all)
        cfg = dict(cfg, _origem_item3=origem3)
        r = avaliar(cfg, df_all)
    except ErroMotor as e:
        print(f'Erro: {e}', file=sys.stderr); return 1
    if '--json' in opts or saida_json:
        out = resultado_json(r, cfg, meta, avisos, df_all)
        if '--busca' in opts:
            out['busca'] = [{'todos_regressores_ate_10pct': bool(m[0]), 'r2': _f(m[2]), 'transf_dependente': m[3],
                             'transf_variaveis': list(m[4]), 'max_significancia_pct': _f(m[5]),
                             'pct_residuos_1_96dp': _f(m[6])} for m in busca(cfg, df_all)]
        if '--saneamento' in opts:
            out['saneamento'] = saneamento(cfg, df_all)
        texto = json.dumps(out, ensure_ascii=False, indent=1, allow_nan=False)
        if saida_json:
            Path(saida_json).write_text(texto + '\n', encoding='utf-8')
        if '--json' in opts:
            print(texto)
    if '--json' not in opts:
        for a in avisos:
            print(f'Aviso: {a}', file=sys.stderr)
        for a in _alertas_e_pendencias(r, cfg, df_all)[0]:
            if a['codigo'] in ('MICRONUMEROSIDADE_NAO_ATENDIDA', 'CODIGO_FORA_DA_AMOSTRA', 'EXTRAPOLACAO_DICOTOMICA',
                               'CAIXA_VALOR_DA_MODA') or (a['codigo'] == 'ENDERECO_INCOMPLETO' and a['nivel'] == 'alerta'):
                print(f"ALERTA: {a['mensagem']}", file=sys.stderr)
        print(relatorio_txt(r, cfg))
        if '--final' in opts:
            print(resultado_final_txt(resultado_final(r, cfg),
                                      _apresentacao().equacao_nao_transformada(cfg, [float(x) for x in r['fit']['b']])))
        if '--saneamento' in opts:
            print(saneamento_txt(saneamento(cfg, df_all)))
    if '--graficos' in opts:
        p1, p2 = graficos(r, cfg, str(Path(cfg_path).resolve().parent))
        print(f'Gráficos: {p1} {p2}', file=sys.stderr if '--json' in opts else sys.stdout)
    return 0


if __name__ == '__main__':
    sys.exit(main())
