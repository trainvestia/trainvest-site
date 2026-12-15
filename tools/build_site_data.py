"""Met à jour les données du site trainvest.ch à partir des fichiers du tableau de bord.

Usage : python3 tools/build_site_data.py <dossier_json_du_tableau_de_bord>
Le dossier doit contenir : historique.json, positions.json, trades.json, bilan_trades.json, watchlist.json
(noms exacts). Les phrases simples affichées pour chaque trade sont dans data/raisons.json
(clé "AAAA-MM-JJ HH:MM|TICKER").
Remplace la ligne `const D={...};` de index.html. Affiche CHANGED ou UNCHANGED, et MISSING_REASONS:... s'il manque des phrases.
"""
import json, os, re, sys

src = sys.argv[1]
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
idx = os.path.join(root, 'index.html')

def load(n, default=None):
    p = os.path.join(src, n)
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else default

def clean(n):
    for a in [' (CH)', ' (parking)', ' (parking 2)', ' (renfort)', ' Group', ' (bon de jouissance)']:
        n = n.replace(a, '')
    return {'iShares Core SMI ETF': 'ETF SMI', 'iShares Core SPI ETF': 'ETF SPI',
            'Energy Select Sector SPDR ETF': 'ETF Énergie US', 'Health Care Select Sector SPDR ETF': 'ETF Santé US'}.get(n, n)

def dm(d):
    y, m, dd = d[:10].split('-'); return f'{dd}.{m}'

SIG = {'✓': 'y', '✗': 'n'}
H = load('historique.json'); P = load('positions.json'); T = load('trades.json', [])
B = load('bilan_trades.json', []); W = load('watchlist.json', [])
R = json.load(open(os.path.join(root, 'data', 'raisons.json'), encoding='utf-8')) if os.path.exists(os.path.join(root, 'data', 'raisons.json')) else {}
assert H and P is not None, 'historique.json / positions.json manquants'

# La 1re ligne de l'historique (jour de départ) est le point 0 ; le graphique commence au 1er jour de bourse public.
h = [[dm(r['date']), r['perf_pct'], round((r['smi_perf_pct'] + r['sp500_perf_pct']) / 2, 2)] for r in H]
pos = [dict(n=clean(p['nom']), buy=p['prix_achat'], cur=p['prix_actuel'], cu=p['devise'], pl=p['pnl_pct'],
            stop=p.get('stop'), obj=p.get('objectif')) for p in P if p['ticker'] != 'CASH']
cash = sum(p['valeur_chf'] for p in P if p['ticker'] == 'CASH')
val = round(sum(p['valeur_chf'] for p in P), 2)
TT = sorted([t for t in T if t['action'] in ('ACHAT', 'VENTE')], key=lambda t: t['date'], reverse=True)
allt = []
for t in TT:
    q = float(t['quantite']); q = int(q) if q == int(q) else q
    allt.append(dict(d=dm(t['date']), a=t['action'] == 'ACHAT', n=clean(t['nom']), tk=t['ticker'], q=q,
                     px=float(t['prix']), cu=t['devise'], chf=float(t['montant_chf'])))
trades, missing = [], []
for t, x in list(zip(TT, allt))[:4]:
    key = t['date'] + '|' + t['ticker']
    if key not in R: missing.append(key)
    unit = 'parts' if 'ETF' in x['n'] else 'actions'
    px = format(x['px'], '.2f').replace('.', ',')
    trades.append(dict(d=x['d'], a=x['a'], n=x['n'], why=R.get(key, ''),
                       m=f"{x['q']} {unit} à {px} {'$' if x['cu'] == 'USD' else 'CHF'}"))
parking = sorted({b['ticker'] for b in B if str(b.get('parking')).lower() in ('true', '1')})
watch = [dict(n=clean(w['nom']), m='Bourse suisse' if w.get('marche') == 'SIX' else 'Bourse américaine',
              s=[SIG.get(w.get(k), '?') for k in ('tendance', 'catalyseur', 'timing', 'fondamentaux')]) for w in W]
last = H[-1]
miss = round(5000 * (1 + h[-1][2] / 100), 2)
# Jour 1 = premier jour de bourse après la remise à zéro (la 1re ligne de l'historique est la base de départ).
start = H[1]['date'] if len(H) > 1 else H[0]['date']
D = dict(start=start, upd=dm(last['date']) + '.' + last['date'][:4], val=val, cash=round(cash, 2), miss=miss,
         h=h if len(H) > 1 else [], pos=pos, trades=trades, all=allt, parking=parking, watch=watch, ntrades=len(allt))

s = open(idx, encoding='utf-8').read()
new = 'const D=' + json.dumps(D, ensure_ascii=False) + ';'
s2, n = re.subn(r'^const D=\{.*\};$', lambda m: new, s, count=1, flags=re.M)
assert n == 1, 'ligne const D introuvable'
if s2 != s:
    open(idx, 'w', encoding='utf-8').write(s2); print('CHANGED')
else:
    print('UNCHANGED')
print('valeur', D['val'], 'perf', h[-1][1] if h else 0, 'positions', len(pos), 'trades', len(allt))
if missing: print('MISSING_REASONS:' + ';'.join(missing))
