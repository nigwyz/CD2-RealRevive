# -*- coding: utf-8 -*-
"""Generate compact markdown rows for ca_info_gun joined with ca_info_item rarity."""
import json, os, sys, io, collections
out = io.StringIO()
BASE = r'C:\BT Revival\serveur\data\tables'
def load(n):
    with open(os.path.join(BASE, n + '.json'), encoding='utf-8') as f:
        return json.load(f)
gun = load('ca_info_gun'); it = load('ca_info_item')
RAR = {1: 'C(普通)', 2: 'F(精良)', 3: 'R(稀有)', 4: 'E(史诗)', 5: 'L(传说)'}
out.write('| id | gun_name | name (zh) | gun_type | rarity | max_dmg | pellets | cap | reload | cadence | bullet_type | boom_range |\n')
out.write('|---|---|---|---|---|---|---|---|---|---|---|---|\n')
fam = collections.OrderedDict()
for k, v in sorted(gun.items(), key=lambda kv: int(kv[0])):
    r = (it.get(k) or {}).get('rarity')
    out.write('| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |\n' % (
        k, v.get('gun_name'), v.get('name'), v.get('gun_type'), RAR.get(r, r),
        v.get('max_damage'), v.get('bullet_num_per_shot'), v.get('capacity'),
        v.get('reload_time'), v.get('shoot_anim_time'), v.get('bullet_type') or '-', v.get('boom_range')))
    fam.setdefault(v.get('gun_name'), []).append(k)
out.write('\nFamilies (%d): ' % len(fam))
out.write(', '.join('%s=%s' % (f, '/'.join(ids)) for f, ids in fam.items()))
out.write('\n')
# stats
fam_types = collections.OrderedDict()
for k, v in sorted(gun.items(), key=lambda kv: int(kv[0])):
    fam_types.setdefault(v.get('gun_name'), set()).add(v.get('gun_type'))
out.write('\nFamily -> gun_type: ' + ', '.join('%s:%s' % (f, sorted(t)) for f, t in fam_types.items()) + '\n')
# missing from ca_info_item?
out.write('\nguns without ca_info_item row: %s\n' % [k for k in gun if k not in it])
out.write('ca_info_item type=1 ids not in ca_info_gun: %s\n' % [k for k, v in it.items() if v.get('type') == 1 and k not in gun and v.get('sub_type') != 7])
# bullet types
bt = collections.Counter(v.get('bullet_type') for v in gun.values())
out.write('bullet_type counts: %s\n' % bt.most_common())
ammo = {k: (v.get('name'), v.get('max_stack')) for k, v in it.items() if v.get('type') == 2}
out.write('ammo items: %s\n' % ammo)
# attachments? type 3?
for t in (3, 5, 6, 7, 9, 11, 12, 13, 20):
    ids = sorted(int(k) for k, v in it.items() if v.get('type') == t and isinstance(k, int))
    out.write('type %s: n=%d ids=%s\n' % (t, len(ids), ids[:40]))
open(r'C:\Users\HP\Desktop\cd-revive\work\btrevival-analysis\tools\out_gun_table.md', 'w', encoding='utf-8').write(out.getvalue())
print('ok')
