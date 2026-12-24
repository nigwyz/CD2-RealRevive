# -*- coding: utf-8 -*-
"""Inspect data/*.json files (non-tables) and saves/classement.json shape."""
import json, os, sys, io, collections
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
DATA = r'C:\BT Revival\serveur\data'
SAVES = r'C:\BT Revival\serveur\saves'

def brief(v, depth=0, maxlist=3):
    if isinstance(v, dict):
        return 'dict(%d): %s' % (len(v), list(v.keys())[:12])
    if isinstance(v, list):
        return 'list(%d): %s' % (len(v), json.dumps(v[:1], ensure_ascii=False)[:140] if v else '')
    if isinstance(v, str):
        return 'str(%d) %r' % (len(v), v[:100])
    return repr(v)

for name in ['armes_bt.json', 'objets_noel.json', 'boutique_jour.json', 'points_interieurs.json',
             'points_interieurs_demo_4096.json', 'ressources_manquantes.json', 'objets_cd.json',
             'protos.json']:
    p = os.path.join(DATA, name)
    with open(p, encoding='utf-8') as f:
        d = json.load(f)
    print('=' * 25, name, '=' * 25)
    if isinstance(d, dict):
        print('top-level dict, keys:', len(d))
        for k, v in list(d.items())[:40]:
            print('  ', repr(k), '->', brief(v))
            if isinstance(v, dict) and len(v) <= 12 and name in ('armes_bt.json', 'objets_noel.json', 'boutique_jour.json'):
                print('      ', json.dumps(v, ensure_ascii=False)[:400])
    else:
        print(type(d), len(d))
