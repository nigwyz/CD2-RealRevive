# -*- coding: utf-8 -*-
import json, os, sys, io, collections
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
BASE = r'C:\BT Revival\serveur\data\tables'
DATA = r'C:\BT Revival\serveur\data'
SAVES = r'C:\BT Revival\serveur\saves'
def load(n, folder=BASE):
    with open(os.path.join(folder, n + '.json'), encoding='utf-8') as f:
        return json.load(f)

SMALL_FULL = ['ca_info_grading', 'ca_info_season_exp', 'ca_info_build_skill', 'ca_info_revive_points', 'ca_info_shop_bundle', 'ca_info_game_item_exchange']
for n in SMALL_FULL:
    d = load(n)
    print('=' * 15, n, len(d), '=' * 15)
    print(json.dumps(d, ensure_ascii=False)[:4500])
    print()

# game_mode summary
gm = load('ca_info_game_mode')
print('=' * 15, 'ca_info_game_mode', len(gm), '=' * 15)
for k, v in sorted(gm.items(), key=lambda kv: int(kv[0])):
    print(k, json.dumps({x: v.get(x) for x in ('game_mode', 'name', 'mode_name', 'has_robot', 'is_show_in_handbook', 'alt_battle_ids', 'battle_id', 'scene_id', 'player_num') if x in v}, ensure_ascii=False)[:230])
print('fields:', list(next(iter(gm.values())).keys()))
print('sample 1:', json.dumps(gm[list(gm.keys())[0]], ensure_ascii=False)[:900])
print()

# summary for medium tables
MED = ['ca_info_build_elf', 'ca_info_china_shop', 'ca_info_conquer_zone', 'ca_info_consume',
       'ca_info_death_mode_zone', 'ca_info_fightteam_box', 'ca_info_fightteam_shop', 'ca_info_reward',
       'ca_info_shop', 'ca_info_trap', 'ca_info_trap_fix_pos', 'ca_info_vehicle_points',
       'ca_info_china_rand_rule', 'ca_info_scene']
for n in MED:
    d = load(n)
    fields = collections.Counter()
    for v in d.values():
        if isinstance(v, dict):
            for f in v: fields[f] += 1
    print('=' * 15, n, len(d), '=' * 15)
    print('fields:', ', '.join('%s:%d' % kv for kv in fields.most_common(30)))
    keys = list(d.keys())[:3]
    for k in keys:
        print(' ', k, json.dumps(d[k], ensure_ascii=False)[:650])
    print()

# build_elf all rows
be = load('ca_info_build_elf')
print('=== ca_info_build_elf all ===')
for k, v in sorted(be.items(), key=lambda kv: int(kv[0])):
    print(k, json.dumps(v, ensure_ascii=False)[:260])
print()
# consume all rows key fields
co = load('ca_info_consume')
print('=== ca_info_consume all ===')
for k, v in sorted(co.items(), key=lambda kv: int(kv[0])):
    print(k, json.dumps({x: v.get(x) for x in ('name','consume_cd','effect_type','effect_param','can_move','max_move_level','cancel_range','anim','attach_socket') if x in v}, ensure_ascii=False)[:220])
print()
# trap all rows summary
tr = load('ca_info_trap')
print('=== ca_info_trap all ===')
for k, v in sorted(tr.items(), key=lambda kv: int(kv[0])):
    print(k, json.dumps({x: v.get(x) for x in ('name','item_id','material_id','max_hp','func_type','cd','effect_time','detect_radius','params','introduce') if x in v}, ensure_ascii=False)[:260])
print()
# reward summary
rw = load('ca_info_reward')
print('=== ca_info_reward samples ===')
for k in list(rw.keys())[:6]:
    print(k, json.dumps(rw[k], ensure_ascii=False)[:400])
# shop
sh = load('ca_info_shop')
print('=== ca_info_shop samples ===')
for k in list(sh.keys())[:6]:
    print(k, json.dumps(sh[k], ensure_ascii=False)[:400])
print('buy_type dist:', collections.Counter(json.dumps(v.get('buy_type')) for v in sh.values()).most_common(10))
print('type dist:', collections.Counter(v.get('type') for v in sh.values()).most_common(10))
print('valid dist:', collections.Counter(v.get('valid') for v in sh.values()).most_common(10))
print()

# armes_bt + objets_noel full
print('=' * 20, 'armes_bt.json FULL', '=' * 20)
print(json.dumps(load('armes_bt', DATA), ensure_ascii=False, indent=1))
print('=' * 20, 'objets_noel.json FULL', '=' * 20)
print(json.dumps(load('objets_noel', DATA), ensure_ascii=False, indent=1))
