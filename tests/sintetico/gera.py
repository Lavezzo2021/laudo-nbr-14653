"""Gera a base SINTÉTICA de testes (nenhum dado real). Determinística: semente fixa.
Uso: python3 tests/sintetico/gera.py  -> grava amostras.csv nesta pasta."""
from pathlib import Path
import numpy as np, pandas as pd

def gera(n=48, semente=14653):
    rng = np.random.default_rng(semente)
    df = pd.DataFrame({
        'id': [f'S{i:03d}' for i in range(1, n + 1)],
        'habilitado': 1,
        'area': rng.uniform(80, 400, n).round(2),
        'dist_marco': rng.uniform(0.5, 9.0, n).round(3),
        'padrao': rng.choice([1, 2, 3], n),
        'esquina': rng.integers(0, 2, n),
    })
    ln_vu = 8.4 - 0.18 * np.log(df.dist_marco) - 0.12 * np.log(df.area) + 0.15 * df.padrao + 0.06 * df.esquina
    df['valor_unitario'] = np.exp(ln_vu + rng.normal(0, 0.07, n)).round(2)
    df['valor_total'] = (df.valor_unitario * df.area).round(2)
    df.loc[[3, 17], 'habilitado'] = 0          # dois dados desabilitados
    return df

if __name__ == '__main__':
    gera().to_csv(Path(__file__).with_name('amostras.csv'), index=False)
