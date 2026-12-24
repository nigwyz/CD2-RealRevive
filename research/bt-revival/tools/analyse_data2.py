# -*- coding: utf-8 -*-
import json, os, sys, io, collections
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
base = r'C:\BT Revival\serveur\data'
rm = json.load(open(base + r'\ressources_manquantes.json', encoding='utf-8'))
for k, v in rm.items():
    print('ressources_manquantes', k, len(v), 'sample', list(v.items())[:2])
pr = json.load(open(base + r'\protos.json', encoding='utf-8'))
print('protos keys:', list(pr.keys()), 'modules:', list(pr['modules'].keys()))
print('proto_ver:', pr['proto_ver'])
m = pr['messages'][0]; print('msg keys:', list(m.keys()), 'sample:', json.dumps(m, ensure_ascii=False)[:400])
print('msg dirs:', collections.Counter(x.get('dir') for x in pr['messages']))
print('msg cmd min/max:', min(x.get('cmd', 0) for x in pr['messages']), max(x.get('cmd', 0) for x in pr['messages']))
print('sample module:', list(pr['modules'].items())[0][0], json.dumps(list(pr['modules'].items())[0][1], ensure_ascii=False)[:300])
oc = json.load(open(base + r'\objets_cd.json', encoding='utf-8'))
for k, v in oc.items():
    if isinstance(v, dict):
        ks = list(v.keys())
        print('objets_cd', k, len(v), 'sample keys:', ks[:3], json.dumps(v[ks[0]], ensure_ascii=False)[:260] if ks else '')
    else:
        print('objets_cd', k, json.dumps(v, ensure_ascii=False)[:300])
# objets_cd ca_info_shop sample & game_item sample
print('objets_cd shop sample:', json.dumps(list(oc['ca_info_shop'].items())[:3], ensure_ascii=False)[:600])
print('objets_cd game_item sample:', json.dumps(list(oc['ca_info_game_item'].items())[:2], ensure_ascii=False)[:700])
print('objets_cd china_shop sample:', json.dumps(list(oc['ca_info_china_shop'].items())[:2], ensure_ascii=False)[:500])
print('objets_cd rand_rule sample:', json.dumps(list(oc['ca_info_china_rand_rule'].items())[:2], ensure_ascii=False)[:400])
print('objets_cd corrections sample:', json.dumps(list(oc['corrections'].items())[:10], ensure_ascii=False)[:900])
print('objets_cd streak sample:', json.dumps(list(oc['ca_info_streak'].items())[:3], ensure_ascii=False)[:400])
print('objets_cd danses:', json.dumps(oc['danses'], ensure_ascii=False)[:800])
# nav bins
for n in ('navigation.bin', 'navigation_demo_4096.bin'):
    p = os.path.join(base, n)
    with open(p, 'rb') as f:
        head = f.read(64)
    print(n, os.path.getsize(p), head[:32])
# game_mode titles
gm = json.load(open(os.path.join(base, 'tables', 'ca_info_game_mode.json'), encoding='utf-8'))
for k, v in sorted(gm.items(), key=lambda kv: int(kv[0])):
    print('mode', k, repr(v.get('title')), 'battle', v.get('alt_battle_ids'), 'robot', v.get('has_robot'), 'handbook', v.get('is_show_in_handbook'), 'default/max', v.get('room_default_player_num'), v.get('room_max_player_num'), 'order', v.get('show_order'))
# share_game_item full for templates / buy types / id-to-slot / tag
s = json.load(open(os.path.join(base, 'tables', 'share_game_item.json'), encoding='utf-8'))
for k in ('MALE_BATTLE_APPEARANCE_TEMPLATE', 'FEMALE_BATTLE_APPEARANCE_TEMPLATE', 'BUY_TYPE_KEY', 'ITEM_TYPE_ID_TO_SLOT', 'ITEM_TYPE_ID_TO_TAG', 'CLOTHES_SLOT_SET', 'CID_TO_PORTRAIT', 'ITEM_TYPE_ID_TO_SLOT'):
    print('SHARE', k, '=', json.dumps(s.get(k), ensure_ascii=False))
# armes_bt lame_givre already seen; check 1542/1543 keys were in armes_bt; count
