# -*- coding: utf-8 -*-
import json, collections, io, sys
out = io.StringIO()
T = r'C:\BT Revival\serveur\data\tables'
gun = json.load(open(T + r'\ca_info_gun.json', encoding='utf-8'))
it = json.load(open(T + r'\ca_info_item.json', encoding='utf-8'))
t1 = [k for k, v in it.items() if v.get('type') == 1]
out.write('type1 count %d\n' % len(t1))
out.write('gun ids in item type1: %d\n' % len([k for k in gun if k in t1]))
out.write('gun ids NOT type1: %s\n' % [(k, it.get(k, {}).get('type'), it.get(k, {}).get('name')) for k in gun if k not in t1])
out.write('type1 not gun: %s\n' % [(k, it[k].get('name'), it[k].get('sub_type')) for k in t1 if k not in gun])
cnt = collections.Counter()
for v in gun.values():
    for f in v: cnt[f] += 1
out.write('fields total %d, present in all 86: %d, >=80: %d\n' % (len(cnt), sum(1 for c in cnt.values() if c == 86), sum(1 for c in cnt.values() if c >= 80)))
out.write('min fields per gun: %d\n' % min(len(v) for v in gun.values()))
open(r'C:\Users\HP\Desktop\cd-revive\work\btrevival-analysis\tools\out_check.txt', 'w', encoding='utf-8').write(out.getvalue())
