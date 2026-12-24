# -*- coding: utf-8 -*-
"""Deep inspection of big tables (gun damage, game_item, item, share_game_item) + all-other summary."""
import json, os, sys, io, collections
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
BASE = r'C:\BT Revival\serveur\data\tables'

def load(n):
    with open(os.path.join(BASE, n + '.json'), encoding='utf-8') as f:
        return json.load(f)

gun = load('ca_info_gun')
print('=== GUN key numeric fields ===')
cols = ('gun_name','gun_type','weapon_id','max_damage','capacity','capacity_ex','bullet_num_per_shot','bullet_type','reload_time','shoot_anim_time','bullet_speed','boom_range','fire_range','max_boom_time','start_distance','strong_distance','instant_hit','hit_boom','special_field')
print('\t'.join(cols))
for k, v in sorted(gun.items(), key=lambda kv: int(kv[0])):
    print('\t'.join(str(v.get(c, '')) for c in cols).replace('\t\t', '\t-\t') + '\tkey=' + k)
print()

item = load('ca_info_item')
print('=== ca_info_item:', len(item), '===')
c = collections.Counter(); fr = collections.defaultdict(collections.Counter)
for k, v in item.items():
    for f, x in v.items():
        fr[f][json.dumps(x, ensure_ascii=False)[:60] if not isinstance(x, (int, float, str)) else x] += 1
allfields = collections.Counter()
for k, v in item.items():
    for f in v: allfields[f] += 1
print('fields(%d):' % len(allfields), ', '.join('%s:%d' % kv for kv in allfields.most_common()))
for f in ('item_class', 'type', 'sub_type', 'rarity', 'max_stack', 'equip_slot_list', 'elt_slot_list', 'can_drop'):
    print(' ', f, '->', dict(fr.get(f, {}).most_common(30)))
print('--- sample item rows by class ---')
seen = set()
for k, v in item.items():
    key = (v.get('item_class'), v.get('type'), v.get('sub_type'))
    if key not in seen:
        seen.add(key)
        print(k, json.dumps(v, ensure_ascii=False)[:700])
print('--- items with type==1 (weapons/grenades) ---')
for k, v in sorted(item.items(), key=lambda kv: int(kv[0]) if kv[0].isdigit() else 0):
    if v.get('type') == 1:
        print(k, json.dumps({x: v.get(x) for x in ('name','item_class','type','sub_type','rarity','can_drop','max_stack','equip_slot_list','gameitem_id','icon','desc') if x in v}, ensure_ascii=False))
print()

print('=== ca_info_game_item:', len(load('ca_info_game_item')), '===')
gi = load('ca_info_game_item')
allfields = collections.Counter()
tv = collections.Counter(); rv = collections.Counter(); sv = collections.Counter(); gv = 0; gl = 0; grp = collections.Counter()
for k, v in gi.items():
    for f in v: allfields[f] += 1
    tv[v.get('type')] += 1
    rv[v.get('rarity')] += 1
    sv[v.get('slot')] += 1
    if v.get('group'): gv += 1; grp[v.get('group')] += 1
    if v.get('item_list'): gl += 1
print('fields(%d):' % len(allfields), ', '.join('%s:%d' % kv for kv in allfields.most_common()))
print('type ->', dict(tv.most_common(60)))
print('rarity ->', dict(rv.most_common()))
print('slot ->', dict(sv.most_common(40)))
print('with group:', gv, 'with item_list:', gl, 'top groups:', grp.most_common(10))
print('--- sample game_item rows by type ---')
seen = set()
for k, v in gi.items():
    t = v.get('type')
    if t not in seen:
        seen.add(t)
        print(k, json.dumps(v, ensure_ascii=False)[:600])
print('--- all type==10 (weapon skin?) entries ---')
for k, v in sorted(gi.items(), key=lambda kv: int(kv[0])):
    if v.get('type') == 10:
        print(k, json.dumps(v, ensure_ascii=False)[:400])
print('--- all type==18 (consumable/channel?) entries ---')
for k, v in sorted(gi.items(), key=lambda kv: int(kv[0])):
    if v.get('type') == 18:
        print(k, json.dumps(v, ensure_ascii=False)[:400])
