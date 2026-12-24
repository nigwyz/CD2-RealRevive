# -*- coding: utf-8 -*-
"""Assemble 09-data-tables.md from report_template.md + live JSON data."""
import json, os, io, sys

TOOLS = r'C:\Users\HP\Desktop\cd-revive\work\btrevival-analysis\tools'
TABLES = r'C:\BT Revival\serveur\data\tables'
DATA = r'C:\BT Revival\serveur\data'
OUT = r'C:\Users\HP\Desktop\cd-revive\work\btrevival-analysis\09-data-tables.md'

def load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)

def fmt_val(val, lead):
    compact = json.dumps(val, ensure_ascii=False, separators=(', ', ': '))
    if len(compact) <= 420:
        return compact
    if isinstance(val, list) and all(isinstance(x, list) for x in val):
        # list of points / polygons: one inner list per line
        inner = ['%s %s' % (lead + ' ', json.dumps(x, ensure_ascii=False, separators=(', ', ': '))) for x in val]
        return '[\n' + ',\n'.join(inner) + '\n' + lead + ']'
    pretty = json.dumps(val, ensure_ascii=False, indent=1)
    return '\n'.join(lead + ln for ln in pretty.splitlines())

def fmt_table(name):
    d = load(os.path.join(TABLES, name + '.json'))
    lines = ['{']
    keys = list(d.keys())
    for i, k in enumerate(keys):
        val = d[k]
        comma = ',' if i < len(keys) - 1 else ''
        lines.append(' %s: %s%s' % (json.dumps(k, ensure_ascii=False), fmt_val(val, ' '), comma))
    lines.append('}')
    return '\n'.join(lines)

def fmt_file(filename):
    d = load(os.path.join(DATA, filename))
    return json.dumps(d, ensure_ascii=False, indent=1)

tpl = open(os.path.join(TOOLS, 'report_template.md'), encoding='utf-8').read()

for name in ('ca_info_drama', 'ca_info_battle_battle', 'ca_info_scene', 'ca_info_buff',
             'ca_info_structure_level', 'ca_info_close_combat', 'ca_info_show_kill_dist',
             'ca_info_small_img_for_gun', 'ca_info_temperature_const'):
    ph = '{{FULL:%s}}' % name
    assert ph in tpl, ph
    tpl = tpl.replace(ph, fmt_table(name))

assert '{{FILE:objets_noel.json}}' in tpl
tpl = tpl.replace('{{FILE:objets_noel.json}}', fmt_file('objets_noel.json'))

gun_md = open(os.path.join(TOOLS, 'out_gun_table.md'), encoding='utf-8').read().strip()
cut = gun_md.find('\nguns without ca_info_item row')
if cut > 0:
    gun_md = gun_md[:cut].strip()
assert '{{GUN_TABLE}}' in tpl
tpl = tpl.replace('{{GUN_TABLE}}', gun_md)

assert '{{' not in tpl, 'unresolved placeholder'
with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
    f.write(tpl)
print('written', OUT, len(tpl), 'chars', tpl.count('\n'), 'lines')
