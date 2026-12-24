# -*- coding: utf-8 -*-
import json, os, sys, io, collections
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
BASE = r'C:\BT Revival\serveur\data\tables'
def load(n):
    with open(os.path.join(BASE, n + '.json'), encoding='utf-8') as f:
        return json.load(f)

gi = load('ca_info_game_item')
by = collections.defaultdict(list)
for k, v in gi.items():
    by[v.get('type')].append((k, v))
print('=== game_item type -> content labels / slots / samples / rarity dist ===')
for t in sorted(by, key=lambda x: (x is None, x)):
    rows = by[t]
    cont = collections.Counter(v.get('content') for _, v in rows).most_common(8)
    slots = collections.Counter(v.get('slot') for _, v in rows if v.get('slot')).most_common(6)
    rar = dict(collections.Counter(v.get('rarity') for _, v in rows).most_common())
    names = [v.get('name') for _, v in rows[:4]]
    print('type=%s n=%d content=%s slots=%s rarity=%s samples=%s' % (t, len(rows), cont, slots, rar, names))
print()
print('=== rarity naming: check code refs to rarity in lobby/classement ===')
print('=== share_game_item keys ===')
s = load('share_game_item')
for k, v in s.items():
    print(' ', k, '->', (json.dumps(v, ensure_ascii=False)[:260] if not isinstance(v, (int, float, str)) else repr(v)))
