#!/usr/bin/env python3
"""List SELinux types used in contexts files but declared in none of the given cil files.
usage: missing_types.py <out.cil> --cil a.cil b.cil ... --ctx kind:file ...   kind = prop|file|service|hwservice"""
import sys, re
args = sys.argv[2:]
cils, ctxs, mode = [], [], None
for a in args:
    if a in ('--cil', '--ctx'): mode = a; continue
    (cils if mode == '--cil' else ctxs).append(a)
declared = set()
for c in cils:
    t = open(c, errors='replace').read()
    declared |= set(re.findall(r'\((?:type|typeattribute|typealias) (\S+?)\)', t))
attr = {'prop': 'property_type', 'file': 'file_type', 'service': 'service_manager_type', 'hwservice': 'hwservice_manager_type'}
missing = {}
for spec in ctxs:
    kind, path = spec.split(':', 1)
    for line in open(path, errors='replace'):
        m = re.search(r'u:object_r:([A-Za-z0-9_]+):s0', line)
        if m and m.group(1) not in declared:
            missing.setdefault(m.group(1), kind)
out = ['; ==== S20FE port: types referenced by LG contexts but defined only in LG vendor policy ====']
for t, k in sorted(missing.items()):
    out += ['(type %s)' % t, '(roletype object_r %s)' % t, '(typeattributeset %s (%s))' % (attr[k], t)]
    if k == 'file':
        out.append('(typeattributeset system_file_type (%s))' % t)
open(sys.argv[1], 'w').write('\n'.join(out) + '\n')
print(len(missing), 'missing types:', ', '.join('%s[%s]' % kv for kv in sorted(missing.items())))
