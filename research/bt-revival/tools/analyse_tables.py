# -*- coding: utf-8 -*-
"""Deep inspection of the big tables."""
import json, os, sys, io, collections
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
BASE = r'C:\BT Revival\serveur\data\tables'

def load(n):
    with open(os.path.join(BASE, n + '.json'), encoding='utf-8') as f:
        return json.load(f)

gun = load('ca_info_gun')
print('=== ca_info_gun:', len(gun), 'entries ===')
allkeys = collections.Counter()
for k, v in gun.items():
    for f in v:
        allkeys[f] += 1
print('fields (%d):' % len(allkeys))
print(', '.join('%s:%d' % kv for kv in allkeys.most_common()))
print()
print('--- sample full entry 1011 ---')
print(json.dumps(gun.get('1011') or list(gun.values())[0], ensure_ascii=False, indent=1))
print('--- ALL gun rows (key, gun_name, name?, gun_type, class/type fields, capacities) ---')
for k, v in sorted(gun.items(), key=lambda kv: int(kv[0])):
    print(k, json.dumps({f: v.get(f) for f in ('gun_name','name','gun_type','gun_class','type','sub_type','weapon_type','capacity','bullet_num','magazine','ammo_num','max_bullet','clipsize','clip_size','shoot_anim_time','damage','base_damage','attr_damage','bt_gun_type','rarity','quality','item_id','show_name') if f in v}, ensure_ascii=False))
