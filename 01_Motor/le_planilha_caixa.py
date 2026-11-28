"""Lê a planilha 'Banco de dados' no formato do Alex (Caixa/SisDEA) e devolve DataFrame com nomes internos."""
import openpyxl, pandas as pd, sys, warnings
warnings.filterwarnings('ignore')
COLS = {1:'id',2:'endereco',3:'numero',4:'bairro',5:'informante',7:'telefone',8:'edificio',9:'valor_total',
        11:'evento',12:'area_total',13:'area_privativa',14:'dist_centro',15:'cub',16:'conservacao',18:'itbi_m2',
        21:'dormitorios',22:'suite12',24:'banheiros',25:'churrasqueira12',26:'piscina12',28:'lazer12',31:'idade',
        32:'mobilia',35:'pavimento',36:'data_evento',37:'data_per',38:'vagas',42:'coordenadas',43:'link',44:'obs'}
def le(caminho):
    ws = openpyxl.load_workbook(caminho, data_only=True)['Banco de dados']
    rows = []
    for r in ws.iter_rows(min_row=5, values_only=True):
        if r[1] is None or not r[2]: continue
        rows.append({v: r[k] for k, v in COLS.items()})
    d = pd.DataFrame(rows)
    d['data_per'] = pd.to_numeric(d['data_per'], errors='coerce')
    d['valor_unitario'] = d['valor_total'] / d['area_privativa']
    d['suite'] = (pd.to_numeric(d['suite12'], errors='coerce') == 2).astype(int)
    # meses desde jan/2000 (escala uniforme, como na legenda da planilha)
    dt = pd.to_datetime(d['data_evento'], errors='coerce')
    d['data_meses'] = (dt.dt.year - 2000) * 12 + dt.dt.month
    return d
if __name__ == '__main__':
    d = le(sys.argv[1]); print(d.shape); print(d.head(3).T)
