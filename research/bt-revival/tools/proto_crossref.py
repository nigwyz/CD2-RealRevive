# -*- coding: utf-8 -*-
"""Cross-reference the BT Revival protocol table (data/protos.json, protos.json export of the
BuildTopia client) with Creative Destruction client protocol tables:
  - protocol_client.json : live CD 3.0.271.0 client (dumped from the running game)
  - protocol_v3210.json  : older CD 3.0.210 table (Reborn v1.2 / same schema)

Outputs (next to this script):
  proto_crossref.json          full machine-readable result (stats, records, diff lists)
  proto_body_differences.md    every shared name whose body layout differs (short change summary)
  proto_id_mismatches.md       shared names with different (cmd,subcmd) + cmd/subcmd collisions
  proto_battle_diffs.md        detailed field-level diffs for fight_pto/fight2_pto/fight_tool_pto
                               and login/game* modules
  proto_only_bt.md             names only in BT (grouped by module)
  proto_only_cd.md             names only in CD 3.0.271.0 (grouped by CMD)
"""
import collections
import io
import json
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

BT_PATH = r'C:\BT Revival\serveur\data\protos.json'
CD_DIR = r'C:\Users\HP\Desktop\cd-revive\work\game\reborn\server\data'
CD_CUR_PATH = os.path.join(CD_DIR, 'protocol_client.json')
CD_OLD_PATH = os.path.join(CD_DIR, 'protocol_v3210.json')
OUT_DIR = os.path.dirname(os.path.abspath(__file__))

WIRE = {
    'INT8': '8B', 'UINT8': '8B', 'INT16': '16B', 'UINT16': '16B', 'INT32': '32B', 'UINT32': '32B',
    'FLOAT': '32B', 'VARINT': 'VARINT', 'VARSTR': 'VARLEN', 'ARRAY': 'VARLEN', 'BINBUFF': 'VARLEN',
    'OPTIONAL': 'VARLEN', 'FVEC3': 'FVEC',
}

BATTLE_MODULES = ('fight_pto', 'fight2_pto', 'fight_tool_pto')
LOGIN_GAME_MODULES = ('login_pto', 'game_pto', 'game2_pto', 'game3_pto', 'game4_pto')


# --------------------------------------------------------------------------------------- loading

def load_bt():
    data = json.load(open(BT_PATH, encoding='utf-8'))
    return data


def load_cd(path):
    raw = json.load(open(path, encoding='utf-8'))
    out = {}
    for name, d in raw.items():
        out[name] = {'CMD': d.get('CMD'), 'SUBCMD': d.get('SUBCMD'), 'BODY': d.get('BODY') or []}
    return out


# --------------------------------------------------------------------------------------- normalisation

def norm_body(body):
    """Normalise a field list [idx, type, name, nested?] recursively.

    Both BT's protos.json (key `body`) and CD's tables (key `BODY`) use the same shape:
      [idx, type, field_name] for scalars / scalar arrays (4th = scalar type name),
      [idx, type, field_name, [ ...sub fields... ]] for ARRAY of structs and OPTIONAL.
    Returns a list of [idx, type, name, nested] where nested is None, a scalar type string,
    or a recursively normalised field list.
    """
    out = []
    for f in body or []:
        idx, typ, name = f[0], f[1], f[2]
        if len(f) > 3:
            extra = f[3]
            nested = norm_body(extra) if isinstance(extra, list) else extra
        else:
            nested = None
        out.append([idx, typ, name, nested])
    return out


def has_struct_nested(nested):
    return isinstance(nested, list)


def _field_desc(f):
    return '%s:%s(%s)' % (f[0], f[2], f[1])


# --------------------------------------------------------------------------------------- body diff

def diff_fields(bt_fields, cd_fields, path='', depth=0):
    """Field-level diff of two normalised field lists. Returns list of change dicts."""
    changes = []
    bt_by = {f[0]: f for f in bt_fields}
    cd_by = {f[0]: f for f in cd_fields}
    for idx in bt_by:
        if idx not in cd_by:
            f = bt_by[idx]
            changes.append({'kind': 'bt_only_field', 'path': path, 'idx': idx, 'bt': f[1] + ' ' + f[2],
                            'cd': None, 'wire': WIRE.get(f[1], '?')})
    for idx in cd_by:
        if idx not in bt_by:
            f = cd_by[idx]
            changes.append({'kind': 'cd_only_field', 'path': path, 'idx': idx, 'bt': None,
                            'cd': f[1] + ' ' + f[2], 'wire': WIRE.get(f[1], '?')})
    for idx in sorted(set(bt_by) & set(cd_by)):
        b, c = bt_by[idx], cd_by[idx]
        wb, wc = WIRE.get(b[1], '?'), WIRE.get(c[1], '?')
        if b[1] != c[1]:
            changes.append({'kind': 'type_changed', 'path': path, 'idx': idx, 'name': b[2],
                            'bt': b[1], 'cd': c[1], 'wire_changed': wb != wc})
        elif b[2] != c[2]:
            changes.append({'kind': 'renamed', 'path': path, 'idx': idx, 'bt': b[2], 'cd': c[2]})
        bn, cn = b[3], c[3]
        if has_struct_nested(bn) or has_struct_nested(cn):
            if has_struct_nested(bn) and has_struct_nested(cn):
                sub_path = (path + '.' if path else '') + '%s[%d]' % (b[2], idx)
                changes.extend(diff_fields(bn, cn, sub_path, depth + 1))
            else:
                changes.append({'kind': 'nested_shape', 'path': path, 'idx': idx, 'name': b[2],
                                'bt': type(bn).__name__ if bn is not None else None,
                                'cd': type(cn).__name__ if cn is not None else None})
        elif bn != cn:
            # scalar array element type changed (e.g. ARRAY FLOAT vs INT32)
            changes.append({'kind': 'array_elem_changed', 'path': path, 'idx': idx, 'name': b[2],
                            'bt': bn, 'cd': cn})
    # order of fields (matters: ARRAY/OPTIONAL struct elements are packed in description order)
    common = set(bt_by) & set(cd_by)
    ob = [f[0] for f in bt_fields if f[0] in common]
    oc = [f[0] for f in cd_fields if f[0] in common]
    if ob != oc:
        changes.append({'kind': 'order_changed', 'path': path, 'bt': ob, 'cd': oc})
    return changes


def classify(changes):
    """Summary class of a body diff."""
    if not changes:
        return 'identical'
    kinds = set(c['kind'] for c in changes)
    if kinds == {'renamed'}:
        return 'names_only'
    if 'wire_changed' in kinds or 'type_changed' in kinds or 'array_elem_changed' in kinds \
            or 'nested_shape' in kinds:
        return 'type_changed'
    if kinds == {'bt_only_field'}:
        return 'fields_removed_in_cd'
    if kinds == {'cd_only_field'}:
        return 'fields_added_in_cd'
    if 'order_changed' in kinds:
        return 'order_changed'
    if kinds <= {'bt_only_field', 'cd_only_field'}:
        return 'fields_added_removed'
    return 'mixed'


def describe_change(c):
    k = c['kind']
    p = (c['path'] + ' ') if c.get('path') else ''
    if k == 'bt_only_field':
        return '%s+BT #%s %s (absent in CD)' % (p, c['idx'], c['bt'])
    if k == 'cd_only_field':
        return '%s+CD #%s %s (absent in BT)' % (p, c['idx'], c['cd'])
    if k == 'type_changed':
        return '%s~#%s %s: BT %s -> CD %s%s' % (p, c['idx'], c.get('name', ''), c['bt'], c['cd'],
                                                  ' [WIRE]' if c.get('wire_changed') else '')
    if k == 'renamed':
        return '%s#%s name: BT %s -> CD %s' % (p, c['idx'], c['bt'], c['cd'])
    if k == 'array_elem_changed':
        return '%s~#%s %s elem: BT %s -> CD %s' % (p, c['idx'], c['name'], c['bt'], c['cd'])
    if k == 'order_changed':
        return '%sorder differs (BT %s / CD %s)' % (p, ','.join(map(str, c['bt'])), ','.join(map(str, c['cd'])))
    if k == 'nested_shape':
        return '%s#%s %s nested shape differs' % (p, c['idx'], c.get('name', ''))
    return json.dumps(c, ensure_ascii=False)


def describe_changes(changes, limit=8):
    parts = [describe_change(c) for c in changes]
    if len(parts) > limit:
        return '; '.join(parts[:limit]) + '; ... (+%d more)' % (len(parts) - limit)
    return '; '.join(parts)


def wire_mismatch_count(changes):
    n = 0
    for c in changes:
        if c['kind'] == 'type_changed' and c.get('wire_changed'):
            n += 1
        elif c['kind'] == 'array_elem_changed':
            n += 1
    return n


# --------------------------------------------------------------------------------------- helpers

def dir_of(name):
    return 'C' if name.startswith('C_') else 'S' if name.startswith('S_') else '?'


def bt_modules_by_cmd(bt):
    return {v['CMD']: k for k, v in bt['modules'].items()}


def md_escape(s):
    return str(s).replace('|', '\\|').replace('\n', ' ')


def main():
    bt = load_bt()
    cd = load_cd(CD_CUR_PATH)
    cd_old = load_cd(CD_OLD_PATH)
    msgs = bt['messages']
    bt_mods = bt['modules']
    cmd2mod = bt_modules_by_cmd(bt)

    # BT maps
    bt_by_name = collections.OrderedDict()
    bt_dups = collections.defaultdict(list)
    for m in msgs:
        n = m['name']
        if n in bt_by_name:
            if bt_by_name[n]['cmd'] != m['cmd'] or bt_by_name[n]['subcmd'] != m['subcmd']:
                bt_dups[n].append(m)
        else:
            bt_by_name[n] = m
    bt_by_key = collections.defaultdict(list)
    for m in msgs:
        bt_by_key[(m['dir'], m['cmd'], m['subcmd'])].append(m['name'])

    # ------------------------------------------------------------------ basic counts
    bt_dir = collections.Counter(m['dir'] for m in msgs)
    cd_dir = collections.Counter(dir_of(n) for n in cd)
    cdo_dir = collections.Counter(dir_of(n) for n in cd_old)
    bt_mod_count = collections.Counter(m['module'] for m in msgs)
    bt_mod_dir = collections.Counter((m['module'], m['dir']) for m in msgs)

    def cd_cmd_count(tab):
        c = collections.Counter()
        unknown = collections.Counter()
        for n, d in tab.items():
            if d['CMD'] in cmd2mod:
                c[cmd2mod[d['CMD']]] += 1
            else:
                unknown[d['CMD']] += 1
        return c, unknown

    cd_mod_count, cd_unknown_cmds = cd_cmd_count(cd)
    cdo_mod_count, cdo_unknown_cmds = cd_cmd_count(cd_old)

    stats = {
        'bt': {
            'path': BT_PATH, 'proto_ver': bt.get('proto_ver'), 'messages': len(msgs),
            'unique_names': len(bt_by_name), 'by_dir': dict(bt_dir),
            'duplicate_names': {n: [{'cmd': m2['cmd'], 'subcmd': m2['subcmd'], 'module': m2['module']}
                                    for m2 in ([bt_by_name[n]] + bt_dups[n])] for n in bt_dups},
            'modules': len(bt_mods), 'by_module': dict(bt_mod_count.most_common()),
            'by_module_dir': {'%s/%s' % k: v for k, v in sorted(bt_mod_dir.items())},
            'bt_only_key_collisions': {('%s/%d/%d' % k): v for k, v in bt_by_key.items() if len(v) > 1},
        },
        'cd_2710': {
            'path': CD_CUR_PATH, 'messages': len(cd), 'by_dir': dict(cd_dir),
            'by_module_via_bt_cmd': dict(cd_mod_count.most_common()),
            'cmds_not_in_bt_modules': dict(sorted(cd_unknown_cmds.items())),
        },
        'cd_3210': {
            'path': CD_OLD_PATH, 'messages': len(cd_old), 'by_dir': dict(cdo_dir),
            'by_module_via_bt_cmd': dict(cdo_mod_count.most_common()),
            'cmds_not_in_bt_modules': dict(sorted(cdo_unknown_cmds.items())),
        },
    }

    # ------------------------------------------------------------------ set comparisons
    names_bt = set(bt_by_name)
    names_cd = set(cd)
    names_old = set(cd_old)

    def compare(tab, label):
        shared = sorted(names_bt & set(tab))
        id_same, id_diff = [], []
        body_same, body_same_names_only, body_diff = [], [], []
        for n in shared:
            b = bt_by_name[n]
            d = tab[n]
            if (b['cmd'], b['subcmd']) == (d['CMD'], d['SUBCMD']):
                id_same.append(n)
            else:
                id_diff.append(n)
            changes = diff_fields(norm_body(b['body']), norm_body(d['BODY']))
            if not changes:
                body_same.append(n)
            elif all(c['kind'] == 'renamed' for c in changes):
                body_same_names_only.append(n)
            else:
                body_diff.append(n)
        return {
            'shared': shared, 'id_same': id_same, 'id_diff': id_diff,
            'body_same_strict': body_same, 'body_names_only': body_same_names_only,
            'body_diff': body_diff,
            'only_bt': sorted(names_bt - set(tab)),
            'only_cd': sorted(set(tab) - names_bt),
        }

    cmp_cur = compare(cd, 'cd_2710')
    cmp_old = compare(cd_old, 'cd_3210')

    stats['bt_vs_cd_2710'] = {
        'shared_names': len(cmp_cur['shared']),
        'shared_pct_of_bt': round(100.0 * len(cmp_cur['shared']) / len(names_bt), 1),
        'shared_pct_of_cd': round(100.0 * len(cmp_cur['shared']) / len(names_cd), 1),
        'same_cmd_subcmd': len(cmp_cur['id_same']),
        'diff_cmd_subcmd': len(cmp_cur['id_diff']),
        'body_identical': len(cmp_cur['body_same_strict']),
        'body_identical_ignoring_field_names': len(cmp_cur['body_same_strict']) + len(cmp_cur['body_names_only']),
        'body_names_only_diff': len(cmp_cur['body_names_only']),
        'body_differ': len(cmp_cur['body_diff']),
        'only_bt': len(cmp_cur['only_bt']),
        'only_cd': len(cmp_cur['only_cd']),
        'only_bt_C': sum(1 for n in cmp_cur['only_bt'] if n.startswith('C_')),
        'only_bt_S': sum(1 for n in cmp_cur['only_bt'] if n.startswith('S_')),
        'only_cd_C': sum(1 for n in cmp_cur['only_cd'] if n.startswith('C_')),
        'only_cd_S': sum(1 for n in cmp_cur['only_cd'] if n.startswith('S_')),
    }
    stats['bt_vs_cd_3210'] = {
        'shared_names': len(cmp_old['shared']),
        'same_cmd_subcmd': len(cmp_old['id_same']),
        'diff_cmd_subcmd': len(cmp_old['id_diff']),
        'body_identical': len(cmp_old['body_same_strict']),
        'body_identical_ignoring_field_names': len(cmp_old['body_same_strict']) + len(cmp_old['body_names_only']),
        'body_names_only_diff': len(cmp_old['body_names_only']),
        'body_differ': len(cmp_old['body_diff']),
        'only_bt': len(cmp_old['only_bt']),
        'only_cd': len(cmp_old['only_cd']),
    }

    # CD 2710 vs 3210 sanity (known from NOTES.md: 99 new, 65 changed bodies)
    cur_only = sorted(names_cd - names_old)
    old_only = sorted(names_old - names_cd)
    changed_bodies = []
    for n in sorted(names_cd & names_old):
        if diff_fields(norm_body(cd_old[n]['BODY']), norm_body(cd[n]['BODY'])):
            changed_bodies.append(n)
    stats['cd_2710_vs_3210'] = {
        'shared': len(names_cd & names_old), 'only_2710': len(cur_only), 'only_3210': len(old_only),
        'changed_ids': sum(1 for n in names_cd & names_old if (cd[n]['CMD'], cd[n]['SUBCMD']) != (cd_old[n]['CMD'], cd_old[n]['SUBCMD'])),
        'changed_bodies': len(changed_bodies),
        'new_2710_in_bt': sum(1 for n in cur_only if n in names_bt),
        'changed_bodies_in_bt': sum(1 for n in changed_bodies if n in names_bt),
        'changed_bodies_where_bt_matches_3210': sum(
            1 for n in changed_bodies if n in names_bt and not diff_fields(norm_body(bt_by_name[n]['body']), norm_body(cd_old[n]['BODY']))),
        'changed_bodies_where_bt_matches_2710': sum(
            1 for n in changed_bodies if n in names_bt and not diff_fields(norm_body(bt_by_name[n]['body']), norm_body(cd[n]['BODY']))),
    }

    # ------------------------------------------------------------------ per-name records (shared with CD 2710)
    records = collections.OrderedDict()
    kind_count = collections.Counter()
    kind_by_dir = collections.Counter()
    for n in cmp_cur['shared']:
        b = bt_by_name[n]
        d = cd[n]
        d0 = cd_old.get(n)
        changes = diff_fields(norm_body(b['body']), norm_body(d['BODY']))
        kind = classify(changes)
        kind_count[kind] += 1
        kind_by_dir[(b['dir'], kind)] += 1
        changes_old = diff_fields(norm_body(b['body']), norm_body(d0['BODY'])) if d0 else None
        id_same = (b['cmd'], b['subcmd']) == (d['CMD'], d['SUBCMD'])
        rec = {
            'name': n, 'dir': b['dir'], 'module': b['module'],
            'bt': {'cmd': b['cmd'], 'subcmd': b['subcmd'], 'body': b['body']},
            'cd_2710': {'cmd': d['CMD'], 'subcmd': d['SUBCMD'], 'body': d['BODY']},
            'cd_3210': ({'cmd': d0['CMD'], 'subcmd': d0['SUBCMD'], 'body': d0['BODY']} if d0 else None),
            'id_same': id_same,
            'body_identical': not changes,
            'kind': kind,
            'wire_mismatches': wire_mismatch_count(changes),
            'diffs': changes,
            'diff_summary': describe_changes(changes),
            'diff_summary_vs_3210': describe_changes(changes_old) if changes_old is not None else None,
            'bt_fields': len(norm_body(b['body'])),
            'cd_fields': len(norm_body(d['BODY'])),
        }
        records[n] = rec

    stats['body_diff_classes_bt_vs_2710'] = dict(kind_count.most_common())
    stats['body_diff_classes_by_dir'] = {'%s/%s' % k: v for k, v in sorted(kind_by_dir.items())}
    stats['wire_mismatch_messages'] = sum(1 for r in records.values() if r['wire_mismatches'] > 0)
    stats['wire_mismatch_fields'] = sum(r['wire_mismatches'] for r in records.values())

    # ------------------------------------------------------------------ per module (BT modules) comparison with CD 2710
    module_stats = collections.OrderedDict()
    for mod in sorted(bt_mods, key=lambda k: bt_mods[k]['CMD']):
        m_msgs = [m for m in msgs if m['module'] == mod]
        m_names = set(m['name'] for m in m_msgs)
        sh = sorted(m_names & names_cd)
        recs = [records[n] for n in sh if n in records]
        module_stats[mod] = {
            'cmd': bt_mods[mod]['CMD'], 'desc': bt_mods[mod].get('DESC', ''),
            'bt_total': len(m_msgs), 'bt_C': sum(1 for m in m_msgs if m['dir'] == 'C'),
            'bt_S': sum(1 for m in m_msgs if m['dir'] == 'S'),
            'shared_with_cd': len(sh),
            'only_bt': sum(1 for n in m_names if n not in names_cd),
            'cd_only_in_cmd': sum(1 for n, d in cd.items() if d['CMD'] == bt_mods[mod]['CMD'] and n not in names_bt),
            'shared_same_id': sum(1 for r in recs if r['id_same']),
            'shared_id_diff': sum(1 for r in recs if not r['id_same']),
            'body_identical': sum(1 for r in recs if r['body_identical']),
            'body_names_only': sum(1 for r in recs if r['kind'] == 'names_only'),
            'body_diff': sum(1 for r in recs if r['kind'] not in ('identical', 'names_only')),
            'wire_mismatch_messages': sum(1 for r in recs if r['wire_mismatches'] > 0),
            'diff_class': dict(collections.Counter(r['kind'] for r in recs).most_common()),
        }
    stats['modules_bt_vs_cd_2710'] = module_stats

    # ------------------------------------------------------------------ id mismatches + collisions
    id_mismatches = collections.OrderedDict()
    for n in cmp_cur['id_diff']:
        b = bt_by_name[n]
        d = cd[n]
        d0 = cd_old.get(n)
        id_mismatches[n] = {
            'dir': b['dir'], 'module': b['module'],
            'bt': [b['cmd'], b['subcmd']], 'cd_2710': [d['CMD'], d['SUBCMD']],
            'cd_3210': [d0['CMD'], d0['SUBCMD']] if d0 else None,
            'cd_2710_name_at_bt_id': None, 'bt_name_at_cd_id': None,
        }
    # who sits at each other's ids?
    cd_by_key = {(dir_of(n), d['CMD'], d['SUBCMD']): n for n, d in cd.items()}
    for n, r in id_mismatches.items():
        b = bt_by_name[n]
        other_cd = cd_by_key.get((r['dir'], b['cmd'], b['subcmd']))
        r['cd_2710_name_at_bt_id'] = other_cd
        other_bt = bt_by_key.get((r['dir'], r['cd_2710'][0], r['cd_2710'][1]))
        r['bt_name_at_cd_2710_id'] = other_bt[0] if other_bt else None

    # same (dir, cmd, subcmd) but different name -> dangerous collisions when mixing tables
    collisions = []
    for m in msgs:
        other = cd_by_key.get((m['dir'], m['cmd'], m['subcmd']))
        if other is not None and other != m['name']:
            d = cd[other]
            collisions.append({
                'dir': m['dir'], 'cmd': m['cmd'], 'subcmd': m['subcmd'],
                'bt_name': m['name'], 'bt_module': m['module'],
                'cd_name': other, 'cd_module': cmd2mod.get(d['CMD'], '?'),
            })
    collisions.sort(key=lambda c: (c['cmd'], c['subcmd'], c['dir']))

    # names whose BT id is free in CD
    cd_ids = set((dir_of(n), d['CMD'], d['SUBCMD']) for n, d in cd.items())
    bt_ids = set((m['dir'], m['cmd'], m['subcmd']) for m in msgs)

    # ------------------------------------------------------------------ BT-only / CD-only grouped
    only_bt_groups = collections.OrderedDict()
    for n in cmp_cur['only_bt']:
        b = bt_by_name[n]
        only_bt_groups.setdefault(b['module'], []).append({
            'name': n, 'dir': b['dir'], 'cmd': b['cmd'], 'subcmd': b['subcmd'],
            'in_cd_3210': n in names_old,
            'body_fields': len(norm_body(b['body'])),
            'handler': b.get('func', ''),
            'desc': b.get('desc', ''),
        })
    only_cd_groups = collections.OrderedDict()
    for n in cmp_cur['only_cd']:
        d = cd[n]
        key = cmd2mod.get(d['CMD'], 'CMD_%d' % d['CMD'])
        only_cd_groups.setdefault(key, []).append({
            'name': n, 'dir': dir_of(n), 'cmd': d['CMD'], 'subcmd': d['SUBCMD'],
            'was_in_cd_3210': n in names_old,
            'body_fields': len(norm_body(d['BODY'])),
        })

    # ------------------------------------------------------------------ notable message lists
    def in_modules(mods):
        return [n for n in cmp_cur['shared'] if bt_by_name[n]['module'] in mods]

    focus = {
        'battle': {
            'modules': list(BATTLE_MODULES),
            'shared': in_modules(BATTLE_MODULES),
            'body_diff': [n for n in in_modules(BATTLE_MODULES) if records[n]['kind'] not in ('identical', 'names_only')],
            'id_diff': [n for n in in_modules(BATTLE_MODULES) if not records[n]['id_same']],
            'only_bt': [n for n in cmp_cur['only_bt'] if bt_by_name[n]['module'] in BATTLE_MODULES],
            'only_cd': [n for n in cmp_cur['only_cd'] if cmd2mod.get(cd[n]['CMD']) in BATTLE_MODULES],
        },
        'login_game': {
            'modules': list(LOGIN_GAME_MODULES),
            'shared': in_modules(LOGIN_GAME_MODULES),
            'body_diff': [n for n in in_modules(LOGIN_GAME_MODULES) if records[n]['kind'] not in ('identical', 'names_only')],
            'id_diff': [n for n in in_modules(LOGIN_GAME_MODULES) if not records[n]['id_same']],
            'only_bt': [n for n in cmp_cur['only_bt'] if bt_by_name[n]['module'] in LOGIN_GAME_MODULES],
            'only_cd': [n for n in cmp_cur['only_cd'] if cmd2mod.get(cd[n]['CMD']) in LOGIN_GAME_MODULES],
        },
    }
    for k in ('battle', 'login_game'):
        f = focus[k]
        f['summary'] = {
            'shared': len(f['shared']),
            'body_diff': len(f['body_diff']),
            'id_diff': len(f['id_diff']),
            'only_bt': len(f['only_bt']),
            'only_cd': len(f['only_cd']),
        }

    # ------------------------------------------------------------------ write JSON
    out = {
        'generated_by': 'tools/proto_crossref.py',
        'stats': stats,
        'id_mismatches': id_mismatches,
        'collisions_same_id_other_name': collisions,
        'focus': focus,
        'only_bt_by_module': only_bt_groups,
        'only_cd_by_module': only_cd_groups,
        'records': records,
        'diff_lists': {
            'body_diff': cmp_cur['body_diff'],
            'names_only_diff': cmp_cur['body_names_only'],
            'body_identical': cmp_cur['body_same_strict'],
            'id_diff': cmp_cur['id_diff'],
            'only_bt': cmp_cur['only_bt'],
            'only_cd': cmp_cur['only_cd'],
            'only_bt_in_cd_3210': [n for n in cmp_cur['only_bt'] if n in names_old],
            'only_cd_that_were_in_cd_3210': [n for n in cmp_cur['only_cd'] if n in names_old],
        },
    }
    with open(os.path.join(OUT_DIR, 'proto_crossref.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    # ------------------------------------------------------------------ markdown tables
    def write(name, lines):
        with open(os.path.join(OUT_DIR, name), 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines) + '\n')

    # 1. body differences
    L = ['# BT vs CD 3.0.271.0 - shared names whose BODY layout differs', '',
         'Generated by tools/proto_crossref.py. "names only" differences are listed separately at the end.', '',
         '| name | dir | module | BT id | CD id | id same | class | wire | changes (BT -> CD) |',
         '|---|---|---|---|---|---|---|---|---|']
    for n in cmp_cur['body_diff']:
        r = records[n]
        L.append('| %s | %s | %s | %d,%d | %d,%d | %s | %s | %d | %s |' % (
            r['name'], r['dir'], r['module'], r['bt']['cmd'], r['bt']['subcmd'],
            r['cd_2710']['cmd'], r['cd_2710']['subcmd'], 'yes' if r['id_same'] else 'NO',
            r['kind'], r['wire_mismatches'], md_escape(r['diff_summary'])))
    L += ['', '## Shared names with identical structure but different field names (%d)' % len(cmp_cur['body_names_only']), '',
          ', '.join('`%s`' % n for n in cmp_cur['body_names_only']), '']
    write('proto_body_differences.md', L)

    # 2. id mismatches + collisions
    L = ['# BT vs CD 3.0.271.0 - cmd/subcmd mismatches and collisions', '',
         '## Same name, different (cmd,subcmd) (%d)' % len(id_mismatches), '',
         '| name | dir | module | BT (cmd,sub) | CD (cmd,sub) | CD msg at BT id | BT msg at CD id | CD 3.0.210 id |',
         '|---|---|---|---|---|---|---|---|']
    for n, r in id_mismatches.items():
        L.append('| %s | %s | %s | %d,%d | %d,%d | %s | %s | %s |' % (
            n, r['dir'], r['module'], r['bt'][0], r['bt'][1], r['cd_2710'][0], r['cd_2710'][1],
            r.get('cd_2710_name_at_bt_id') or '-', r.get('bt_name_at_cd_2710_id') or '-',
            ('%d,%d' % tuple(r['cd_3210'])) if r['cd_3210'] else '-'))
    L += ['', '## Same (dir,cmd,subcmd) but different name (%d)' % len(collisions), '',
          '| dir | cmd | subcmd | BT name (module) | CD name (module) |', '|---|---|---|---|---|']
    for c in collisions:
        L.append('| %s | %d | %d | %s (%s) | %s (%s) |' % (c['dir'], c['cmd'], c['subcmd'], c['bt_name'],
                                                           c['bt_module'], c['cd_name'], c['cd_module']))
    write('proto_id_mismatches.md', L)

    # 3. focus: battle + login/game detailed diffs
    L = ['# BT vs CD 3.0.271.0 - battle and login/game modules in detail', '']
    for key, title in (('battle', 'Battle messages (fight_pto, fight2_pto, fight_tool_pto)'),
                       ('login_game', 'Login / game messages (login_pto, game_pto, game2_pto, game3_pto, game4_pto)')):
        f = focus[key]
        L += ['## %s' % title, '',
              '- shared names: %d, body differs: %d, id differs: %d, BT-only: %d, CD-only: %d' % (
                  f['summary']['shared'], f['summary']['body_diff'], f['summary']['id_diff'],
                  f['summary']['only_bt'], f['summary']['only_cd']), '',
              '### Shared messages with body differences (%d)' % len(f['body_diff']), '',
              '| name | dir | module | class | wire | changes |', '|---|---|---|---|---|---|']
        for n in f['body_diff']:
            r = records[n]
            L.append('| %s | %s | %s | %s | %d | %s |' % (n, r['dir'], r['module'], r['kind'],
                                                          r['wire_mismatches'], md_escape(r['diff_summary'])))
        L += ['', '### Shared messages with different (cmd,subcmd) (%d)' % len(f['id_diff']), '']
        for n in f['id_diff']:
            r = records[n]
            L.append('- `%s`: BT %d,%d vs CD %d,%d' % (n, r['bt']['cmd'], r['bt']['subcmd'],
                                                       r['cd_2710']['cmd'], r['cd_2710']['subcmd']))
        L += ['', '### BT-only messages in these modules (%d)' % len(f['only_bt']), '']
        for n in f['only_bt']:
            b = bt_by_name[n]
            L.append('- `%s` (%s %d,%d) %s' % (n, b['dir'], b['cmd'], b['subcmd'], ('[also in CD 3.0.210]' if n in names_old else '')))
        L += ['', '### CD-only messages in these modules (%d)' % len(f['only_cd']), '']
        for n in f['only_cd']:
            d = cd[n]
            L.append('- `%s` (%s %d,%d) %s' % (n, dir_of(n), d['CMD'], d['SUBCMD'], ('[was in CD 3.0.210]' if n in names_old else '[new in 3.0.271.0]')))
        L.append('')
    write('proto_battle_diffs.md', L)

    # 4. only BT
    L = ['# Messages in BT protos.json but not in CD 3.0.271.0 (%d)' % len(cmp_cur['only_bt']), '']
    for mod, items in only_bt_groups.items():
        L += ['## %s (%d)' % (mod, len(items)), '', '| name | dir | cmd,sub | in CD 3.0.210 | fields | handler/func |', '|---|---|---|---|---|---|']
        for it in items:
            L.append('| %s | %s | %d,%d | %s | %d | %s |' % (it['name'], it['dir'], it['cmd'], it['subcmd'],
                                                            'yes' if it['in_cd_3210'] else 'no', it['body_fields'], it['handler']))
        L.append('')
    write('proto_only_bt.md', L)

    # 5. only CD
    L = ['# Messages in CD 3.0.271.0 but not in BT protos.json (%d)' % len(cmp_cur['only_cd']), '']
    for mod, items in only_cd_groups.items():
        L += ['## %s (%d)' % (mod, len(items)), '', '| name | dir | cmd,sub | was in CD 3.0.210 | fields |', '|---|---|---|---|---|']
        for it in items:
            L.append('| %s | %s | %d,%d | %s | %d |' % (it['name'], it['dir'], it['cmd'], it['subcmd'],
                                                      'yes' if it['was_in_cd_3210'] else 'no', it['body_fields']))
        L.append('')
    write('proto_only_cd.md', L)

    # ------------------------------------------------------------------ console summary
    print('BT messages: %d (C=%d, S=%d), unique names %d, %d modules, proto_ver %s' % (
        stats['bt']['messages'], bt_dir['C'], bt_dir['S'], stats['bt']['unique_names'], len(bt_mods), bt.get('proto_ver')))
    print('CD 3.0.271.0 messages: %d (C=%d, S=%d)' % (len(cd), cd_dir['C'], cd_dir['S']))
    print('CD 3.0.210   messages: %d (C=%d, S=%d)' % (len(cd_old), cdo_dir['C'], cdo_dir['S']))
    print()
    for label, s in (('BT vs CD 3.0.271.0', stats['bt_vs_cd_2710']), ('BT vs CD 3.0.210', stats['bt_vs_cd_3210'])):
        print('%s: shared %d | same id %d, id diff %d | body identical %d (+%d names-only), differ %d | BT-only %d, CD-only %d' % (
            label, s['shared_names'], s['same_cmd_subcmd'], s['diff_cmd_subcmd'], s['body_identical'],
            s['body_names_only_diff'], s['body_differ'], s['only_bt'], s['only_cd']))
    print('body diff classes:', stats['body_diff_classes_bt_vs_2710'])
    print('wire-type mismatch messages: %d (%d fields)' % (stats['wire_mismatch_messages'], stats['wire_mismatch_fields']))
    print('id mismatches: %d, same-id-other-name collisions: %d' % (len(id_mismatches), len(collisions)))
    print('CD 2710 vs 3210:', stats['cd_2710_vs_3210'])
    print()
    print('Focus battle:', focus['battle']['summary'], 'login/game:', focus['login_game']['summary'])
    print('written:', ', '.join(sorted(f for f in os.listdir(OUT_DIR) if f.startswith('proto_') and f != 'proto_crossref.py')))


if __name__ == '__main__':
    main()
