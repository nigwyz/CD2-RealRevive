# -*- coding: utf-8 -*-
"""Scan the decompiled BT Revival server tree (serveur/**/*.py, pycdc output) for protocol message
names (regex \\b[CS]_[A-Z][A-Z0-9_]+) and classify how each one is used:

  C_*  : registered as a handler via @handler(...) / @core.handler(...) / @lobby_handler(...),
         with a handled / stub (body = pass / accept_silently / ignore) marker, or only mentioned
         in code/comments/logs.
  S_*  : passed to a send-like call (sess.send, *.push, push_joueur, push_sessions, push_bot,
         push_near, envoyer, moi, encoder, ...) -> "sent", or only mentioned otherwise.

Cross-checks every referenced name against BT data/protos.json and the CD protocol tables.

Outputs (next to this script):
  referenced_messages.json
  referenced_messages.md
"""
import ast
import collections
import io
import json
import os
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

SRC_ROOT = r'C:\Users\HP\Desktop\cd-revive\work\btrevival-src\serveur'
BT_PATH = r'C:\BT Revival\serveur\data\protos.json'
CD_DIR = r'C:\Users\HP\Desktop\cd-revive\work\game\reborn\server\data'
CD_CUR_PATH = os.path.join(CD_DIR, 'protocol_client.json')
CD_OLD_PATH = os.path.join(CD_DIR, 'protocol_v3210.json')
OUT_DIR = os.path.dirname(os.path.abspath(__file__))

NAME_RE = re.compile(r'\b([CS]_[A-Z][A-Z0-9_]+)\b')


def valid_name(nm):
    """Filter regex artefacts: prefix checks like 'C_FIGHT' (core.py startswith) and docstring
    line-wrap fragments like 'C_GAME_GET_' that end with an underscore. Every real BT/CD message
    name has the form C_<AREA>_<REST> (at least two underscores)."""
    return nm.count('_') >= 2 and not nm.endswith('_')


HANDLER_DECOS = ('handler', 'lobby_handler')
STUB_CALLEES = ('accept_silently', 'ignore')
SKIP_CALLEES = ('startswith', 'endswith', 'handler', 'lobby_handler')


def rel(p):
    return os.path.relpath(p, SRC_ROOT).replace('\\', '/')


def callee_name(node):
    f = node.func
    parts = []
    while isinstance(f, ast.Attribute):
        parts.append(f.attr)
        f = f.value
    if isinstance(f, ast.Name):
        parts.append(f.id)
    elif isinstance(f, ast.Call):
        parts.append(callee_name(f) + '()')
    else:
        parts.append('?')
    return '.'.join(reversed(parts))


def deco_call_name(dec):
    if not isinstance(dec, ast.Call):
        return None
    return callee_name(dec)


def body_is_stub(fn):
    stmts = list(fn.body)
    # strip docstring
    if stmts and isinstance(stmts[0], ast.Expr) and isinstance(stmts[0].value, ast.Constant) \
            and isinstance(stmts[0].value.value, str):
        stmts = stmts[1:]
    if not stmts:
        return True, 'empty'
    if all(isinstance(s, ast.Pass) for s in stmts):
        return True, 'pass'
    if len(stmts) == 1 and isinstance(stmts[0], ast.Expr) and isinstance(stmts[0].value, ast.Call):
        cn = callee_name(stmts[0].value)
        if cn.split('.')[-1] in STUB_CALLEES:
            return True, cn
    # a call to a local helper named accept_* counts as stub
    if len(stmts) <= 2:
        for s in stmts:
            if isinstance(s, ast.Expr) and isinstance(s.value, ast.Call):
                cn = callee_name(s.value).split('.')[-1]
                if cn.startswith('accept'):
                    return True, cn
    return False, None


def main():
    bt = json.load(open(BT_PATH, encoding='utf-8'))
    cd = json.load(open(CD_CUR_PATH, encoding='utf-8'))
    cd_old = json.load(open(CD_OLD_PATH, encoding='utf-8'))
    bt_by_name = {}
    for m in bt['messages']:
        bt_by_name.setdefault(m['name'], m)
    bt_names = set(bt_by_name)
    cd_names = set(cd)
    old_names = set(cd_old)

    # ---------------------------------------------------------------- raw regex scan (line numbers)
    file_texts = {}
    regex_occ = collections.defaultdict(lambda: collections.defaultdict(list))  # name -> file -> [lines]
    for dp, dn, fn in os.walk(SRC_ROOT):
        for f in sorted(fn):
            if not f.endswith('.py'):
                continue
            p = os.path.join(dp, f)
            txt = open(p, encoding='utf-8', errors='replace').read()
            file_texts[rel(p)] = txt
            for i, line in enumerate(txt.splitlines(), 1):
                for m in NAME_RE.finditer(line):
                    if valid_name(m.group(1)):
                        regex_occ[m.group(1)][rel(p)].append(i)

    # ---------------------------------------------------------------- AST scan
    handlers = collections.OrderedDict()       # name -> list of registration dicts
    registered_names = set()
    s_sends = collections.defaultdict(lambda: {'files': collections.defaultdict(list),
                                               'callees': collections.Counter()})
    s_other = collections.defaultdict(list)    # name -> [file:line ...]
    c_reg_lines = collections.defaultdict(set)  # file -> set of lines with registered literals
    s_send_lines = collections.defaultdict(set)  # file -> set of lines with send literals
    parse_errors = []

    for frel, txt in sorted(file_texts.items()):
        p = os.path.join(SRC_ROOT, frel.replace('/', os.sep))
        try:
            tree = ast.parse(txt)
        except SyntaxError as e:
            parse_errors.append((frel, e.lineno, str(e)))
            continue

        # 1. handler registrations
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for dec in node.decorator_list:
                cn = deco_call_name(dec)
                if cn is None:
                    continue
                short = cn.split('.')[-1]
                if short not in HANDLER_DECOS:
                    continue
                stub, stub_kind = body_is_stub(node)
                for a in dec.args:
                    if isinstance(a, ast.Constant) and isinstance(a.value, str) and NAME_RE.fullmatch(a.value) \
                            and valid_name(a.value):
                        nm = a.value
                        reg = {
                            'file': frel, 'line': dec.lineno, 'def_line': node.lineno,
                            'function': node.name, 'decorator': short, 'async': isinstance(node, ast.AsyncFunctionDef),
                            'stub': stub, 'stub_kind': stub_kind,
                        }
                        handlers.setdefault(nm, []).append(reg)
                        registered_names.add(nm)
                        c_reg_lines[frel].add(a.lineno)

        # 2. call arguments -> which S_ literals are sent / which C_ literals are registered
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            cn = callee_name(node)
            short = cn.split('.')[-1]
            if short in SKIP_CALLEES:
                continue
            for arg in node.args:
                for sub in ast.walk(arg):
                    if isinstance(sub, ast.Constant) and isinstance(sub.value, str) and NAME_RE.fullmatch(sub.value) \
                            and valid_name(sub.value):
                        nm = sub.value
                        if nm.startswith('S_'):
                            s_sends[nm]['files'][frel].append(sub.lineno)
                            s_sends[nm]['callees'][short] += 1
                            s_send_lines[frel].add(sub.lineno)
                        elif nm.startswith('C_'):
                            # C_ literal passed to a non-handler call (e.g. core.QUIET.update) -> not a registration
                            pass

    # 3. every regex occurrence that is neither a handler registration literal nor a send literal
    other_occ = collections.defaultdict(lambda: collections.defaultdict(list))
    for nm, files in regex_occ.items():
        for frel, lines in files.items():
            for ln in lines:
                if nm.startswith('C_') and ln in c_reg_lines.get(frel, ()):
                    continue
                if nm.startswith('S_') and ln in s_send_lines.get(frel, ()):
                    continue
                other_occ[nm][frel].append(ln)

    # ---------------------------------------------------------------- build records
    def clean_files(d):
        return collections.OrderedDict((f, sorted(set(v))) for f, v in sorted(d.items()))

    c_all = sorted(n for n in regex_occ if n.startswith('C_'))
    s_all = sorted(n for n in regex_occ if n.startswith('S_'))

    c_records = collections.OrderedDict()
    for nm in c_all:
        regs = handlers.get(nm)
        c_records[nm] = {
            'kind': 'handled' if regs and not all(r['stub'] for r in regs) else ('stub' if regs else 'referenced_only'),
            'registered': bool(regs),
            'registrations': regs or [],
            'mentioned_in': clean_files(other_occ.get(nm, {})),
            'in_bt_protos': nm in bt_names,
            'bt_module': bt_by_name[nm]['module'] if nm in bt_names else None,
            'bt_cmd': [bt_by_name[nm]['cmd'], bt_by_name[nm]['subcmd']] if nm in bt_names else None,
            'in_cd_2710': nm in cd_names,
            'in_cd_3210': nm in old_names,
            'occurrences': sum(len(v) for v in regex_occ[nm].values()),
        }
    s_records = collections.OrderedDict()
    for nm in s_all:
        sent_files = s_sends[nm]['files'] if nm in s_sends else {}
        s_records[nm] = {
            'kind': 'sent' if sent_files else 'referenced_only',
            'sent': bool(sent_files),
            'sent_in': collections.OrderedDict((f, sorted(set(v))) for f, v in sorted(sent_files.items())),
            'callees': dict(s_sends[nm]['callees'].most_common()) if nm in s_sends else {},
            'mentioned_in': clean_files(other_occ.get(nm, {})),
            'in_bt_protos': nm in bt_names,
            'bt_module': bt_by_name[nm]['module'] if nm in bt_names else None,
            'bt_cmd': [bt_by_name[nm]['cmd'], bt_by_name[nm]['subcmd']] if nm in bt_names else None,
            'in_cd_2710': nm in cd_names,
            'in_cd_3210': nm in old_names,
            'occurrences': sum(len(v) for v in regex_occ[nm].values()),
        }

    referenced = set(c_all) | set(s_all)
    missing = sorted(referenced - bt_names)
    missing_c = [n for n in missing if n.startswith('C_')]
    missing_s = [n for n in missing if n.startswith('S_')]

    # protos messages never referenced in code, and protos C_ messages with no registered handler
    never = sorted(bt_names - referenced)
    protos_c = sorted(n for n in bt_names if n.startswith('C_'))
    protos_s = sorted(n for n in bt_names if n.startswith('S_'))
    protos_c_no_handler = [n for n in protos_c if n not in registered_names]
    protos_c_handled = [n for n in protos_c if n in handlers and not all(r['stub'] for r in handlers[n])]
    protos_c_stub_only = [n for n in protos_c if n in handlers and all(r['stub'] for r in handlers[n])]
    protos_s_sent = [n for n in protos_s if n in s_sends]
    protos_s_other = [n for n in protos_s if n in referenced and n not in s_sends]

    # handlers registered for C_ names that are NOT in BT protos
    reg_missing = [n for n in handlers if n not in bt_names]

    # per-file grouping
    c_by_file = collections.OrderedDict()
    for nm in c_all:
        r = c_records[nm]
        if r['registered']:
            for reg in r['registrations']:
                c_by_file.setdefault(reg['file'], []).append((nm, reg))
    s_by_file = collections.OrderedDict()
    for nm in s_all:
        r = s_records[nm]
        if r['sent']:
            for f in r['sent_in']:
                s_by_file.setdefault(f, []).append(nm)
    for f in c_by_file:
        c_by_file[f].sort(key=lambda x: (x[1]['line'], x[0]))
    for f in s_by_file:
        s_by_file[f].sort()

    # module distribution of registered handlers
    mod_handled = collections.Counter()
    for nm in handlers:
        r = c_records.get(nm)
        if r and r['in_bt_protos']:
            mod_handled[r['bt_module']] += 1
    mod_sent = collections.Counter()
    for nm in s_sends:
        r = s_records.get(nm)
        if r and r['in_bt_protos']:
            mod_sent[r['bt_module']] += 1

    summary = {
        'files_scanned': len(file_texts),
        'parse_errors': parse_errors,
        'distinct_names_referenced': len(referenced),
        'distinct_C_referenced': len(c_all),
        'distinct_S_referenced': len(s_all),
        'regex_occurrences_total': sum(len(v) for files in regex_occ.values() for v in files.values()),
        'C_registered_names': len(registered_names),
        'C_handled_names': sum(1 for n in handlers if not all(r['stub'] for r in handlers[n])),
        'C_stub_only_names': sum(1 for n in handlers if all(r['stub'] for r in handlers[n])),
        'C_registered_occurrences': sum(len(v) for n in handlers for v in [handlers[n]]),
        'C_referenced_only_names': len([n for n in c_all if n not in handlers]),
        'S_sent_names': len(s_sends),
        'S_referenced_only_names': len([n for n in s_all if n not in s_sends]),
        'missing_from_protos_total': len(missing),
        'missing_from_protos_C': len(missing_c),
        'missing_from_protos_S': len(missing_s),
        'protos_names': len(bt_names),
        'protos_C': len(protos_c),
        'protos_S': len(protos_s),
        'protos_C_with_nonstub_handler': len(protos_c_handled),
        'protos_C_with_stub_handler_only': len(protos_c_stub_only),
        'protos_C_without_handler': len(protos_c_no_handler),
        'protos_S_sent': len(protos_s_sent),
        'protos_S_referenced_not_sent': len(protos_s_other),
        'protos_never_referenced': len(never),
        'registered_but_missing_from_protos': reg_missing,
        'handlers_by_module': dict(mod_handled.most_common()),
        'sent_by_module': dict(mod_sent.most_common()),
        'handlers_by_file': collections.OrderedDict((f, len(v)) for f, v in sorted(c_by_file.items(), key=lambda kv: -len(kv[1]))),
        'sent_by_file': collections.OrderedDict((f, len(v)) for f, v in sorted(s_by_file.items(), key=lambda kv: -len(kv[1]))),
    }

    out = {
        'generated_by': 'tools/scan_referenced.py',
        'source_root': SRC_ROOT,
        'summary': summary,
        'handlers': handlers,
        'c_messages': c_records,
        's_messages': s_records,
        'missing_from_protos': {
            'all': missing, 'C': missing_c, 'S': missing_s,
            'detail': [{'name': n, 'dir': n[:1], 'in_cd_2710': n in cd_names, 'in_cd_3210': n in old_names,
                        'registrations': handlers.get(n, []),
                        'sent_in': dict(s_records[n]['sent_in']) if n in s_records else {},
                        'mentioned_in': dict((c_records.get(n) or s_records.get(n))['mentioned_in'])} for n in missing],
        },
        'protos_c_without_handler': protos_c_no_handler,
        'protos_c_stub_only': protos_c_stub_only,
        'protos_s_referenced_not_sent': protos_s_other,
        'protos_never_referenced': {'count': len(never), 'C': [n for n in never if n.startswith('C_')],
                                    'S': [n for n in never if n.startswith('S_')]},
    }
    with open(os.path.join(OUT_DIR, 'referenced_messages.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    # ---------------------------------------------------------------- markdown
    L = []
    A = L.append
    A('# BT Revival server code - message names referenced (decompiled tree scan)')
    A('')
    A('Generated by `tools/scan_referenced.py` from `%s/**/*.py` (pycdc output, %d files).' % (SRC_ROOT, len(file_texts)))
    A('')
    A('## Summary')
    A('')
    A('| metric | count |')
    A('|---|---|')
    for k in ('distinct_names_referenced', 'distinct_C_referenced', 'distinct_S_referenced', 'regex_occurrences_total',
              'C_registered_names', 'C_handled_names', 'C_stub_only_names', 'C_referenced_only_names',
              'S_sent_names', 'S_referenced_only_names', 'missing_from_protos_total', 'missing_from_protos_C',
              'missing_from_protos_S', 'protos_names', 'protos_C', 'protos_S', 'protos_C_with_nonstub_handler',
              'protos_C_with_stub_handler_only', 'protos_C_without_handler', 'protos_S_sent',
              'protos_S_referenced_not_sent', 'protos_never_referenced'):
        A('| %s | %s |' % (k, summary[k]))
    A('')
    A('Note: `C_handled_names` counts names with at least one non-stub handler (a handler whose body is not just')
    A('`pass` / `accept_silently` / `ignore`); many of those are still minimal acks. `C_registered_names` includes stubs.')
    A('')
    A('Handlers by BT module (registered C_ names that exist in protos.json):')
    A('')
    A('| module | handlers | S_ names sent |')
    A('|---|---|---|')
    mods = sorted(set(mod_handled) | set(mod_sent), key=lambda m: -(mod_handled.get(m, 0) + mod_sent.get(m, 0)))
    for m in mods:
        A('| %s | %d | %d |' % (m, mod_handled.get(m, 0), mod_sent.get(m, 0)))
    A('')

    A('## C_ messages registered as handlers, grouped by file (%d names)' % len(registered_names))
    A('')
    A('"stub" = body is only pass / accept_silently / ignore. Line = decorator line.')
    A('')
    for f, items in c_by_file.items():
        A('### %s (%d)' % (f, len(items)))
        A('')
        A('| line | message | handler function | stub | in protos | module |')
        A('|---|---|---|---|---|---|')
        for nm, reg in items:
            r = c_records[nm]
            A('| %d | %s | %s | %s | %s | %s |' % (
                reg['line'], nm, reg['function'], ('STUB (%s)' % (reg['stub_kind'] or 'pass')) if reg['stub'] else 'no',
                'yes' if r['in_bt_protos'] else 'NO', r['bt_module'] or '-'))
        A('')

    A('## S_ messages sent, grouped by file (%d names)' % len(s_sends))
    A('')
    for f, names in s_by_file.items():
        A('### %s (%d)' % (f, len(names)))
        A('')
        for nm in names:
            r = s_records[nm]
            lines = r['sent_in'][f]
            A('- `%s` (line %s; %s; callees: %s)' % (
                nm, ', '.join(str(x) for x in lines[:8]) + ('...' if len(lines) > 8 else ''),
                (('%s %d,%d' % (r['bt_module'], r['bt_cmd'][0], r['bt_cmd'][1])) if r['in_bt_protos'] else 'NOT IN PROTOS'),
                ', '.join(r['callees'])))
        A('')

    A('## Referenced names missing from BT protos.json (%d)' % len(missing))
    A('')
    if not missing:
        A('None.')
    else:
        A('| name | registrations / sends | in CD 3.0.271.0 | in CD 3.0.210 | where |')
        A('|---|---|---|---|---|')
        for it in out['missing_from_protos']['detail']:
            where = []
            for reg in it['registrations']:
                where.append('%s:%d (%s)' % (reg['file'], reg['line'], 'stub' if reg['stub'] else 'handler'))
            for f, lines in it['sent_in'].items():
                where.append('%s:%s (send)' % (f, ','.join(str(x) for x in lines[:5])))
            for f, lines in (it['mentioned_in'] or {}).items():
                where.append('%s:%s (mentioned)' % (f, ','.join(str(x) for x in lines[:5])))
            A('| %s | %s | %s | %s | %s |' % (
                it['name'], 'handler' if it['registrations'] else ('sent' if it['sent_in'] else 'mentioned'),
                'yes' if it['in_cd_2710'] else 'no', 'yes' if it['in_cd_3210'] else 'no', '; '.join(where)))
    A('')

    A('## C_ names referenced in code but not registered as handlers (%d)' % len([n for n in c_all if n not in handlers]))
    A('')
    for nm in c_all:
        if nm in handlers:
            continue
        r = c_records[nm]
        where = '; '.join('%s:%s' % (f, ','.join(str(x) for x in ls[:6])) for f, ls in r['mentioned_in'].items())
        A('- `%s` - %s - %s%s' % (nm, where, ('in protos (%s)' % r['bt_module']) if r['in_bt_protos'] else 'NOT in protos',
                                  '' if r['in_bt_protos'] else ('; in CD 2710' if r['in_cd_2710'] else '')))
    A('')

    A('## S_ names referenced only outside send-like calls (QUIET sets, logs, comparisons) (%d)' % len([n for n in s_all if n not in s_sends]))
    A('')
    for nm in s_all:
        if nm in s_sends:
            continue
        r = s_records[nm]
        where = '; '.join('%s:%s' % (f, ','.join(str(x) for x in ls[:6])) for f, ls in r['mentioned_in'].items())
        A('- `%s` - %s' % (nm, where))
    A('')

    A('## BT protos.json C_ messages with no registered handler in the decompiled tree (%d)' % len(protos_c_no_handler))
    A('')
    A(', '.join('`%s`' % n for n in protos_c_no_handler))
    A('')
    A('## BT protos.json S_ messages never passed to a send call in code (%d of %d)' % (len(protos_s) - len(protos_s_sent), len(protos_s)))
    A('')
    A('Never referenced at all: %d; referenced but not sent: %s' % (
        len([n for n in protos_s if n not in referenced]), ', '.join('`%s`' % n for n in protos_s_other) or 'none'))
    A('')

    with open(os.path.join(OUT_DIR, 'referenced_messages.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(L) + '\n')

    # ---------------------------------------------------------------- console
    print('files scanned:', len(file_texts), 'parse errors:', len(parse_errors))
    print('distinct names referenced: %d (C %d, S %d); occurrences %d' % (
        len(referenced), len(c_all), len(s_all), summary['regex_occurrences_total']))
    print('C registered: %d (handled %d, stub-only %d); C referenced-only: %d' % (
        len(registered_names), summary['C_handled_names'], summary['C_stub_only_names'], summary['C_referenced_only_names']))
    print('S sent: %d; S referenced-only: %d' % (len(s_sends), summary['S_referenced_only_names']))
    print('missing from BT protos: %d (C %d, S %d)' % (len(missing), len(missing_c), len(missing_s)))
    print('  missing names:', ', '.join(missing))
    print('protos: C %d -> nonstub handler %d, stub-only %d, no handler %d; S %d -> sent %d, referenced not sent %d' % (
        len(protos_c), len(protos_c_handled), len(protos_c_stub_only), len(protos_c_no_handler), len(protos_s),
        len(protos_s_sent), len(protos_s_other)))
    print('protos never referenced in code:', len(never))
    print('handlers by module:', summary['handlers_by_module'])
    print('sent by module:', summary['sent_by_module'])


if __name__ == '__main__':
    main()
