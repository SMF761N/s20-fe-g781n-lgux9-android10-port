#!/usr/bin/env python3
"""Build a debug plat_sepolicy.cil: LG plat + su domain + every domain permissive.
usage: gensel.py <lg_plat.cil> <out.cil> <other_cil_for_domain_scan>..."""
import sys, re

plat = open(sys.argv[1]).read()
src = [plat] + [open(f).read() for f in sys.argv[3:]]

def attr_members(text, attr):
    out = set()
    for m in re.finditer(r'\(typeattributeset ' + re.escape(attr) + r' \(([^()]*)\)\)', text):
        out.update(m.group(1).split())
    return out

domains = set()
for t in src:
    domains |= attr_members(t, 'domain')
declared_types = set()
for t in src:
    declared_types |= set(re.findall(r'\(type (\S+)\)', t))
already = set()
for t in src:
    already |= set(re.findall(r'\(typepermissive (\S+)\)', t))
domains = sorted(d for d in domains if d in declared_types and d not in already)

add = ['', '; ==== S20FE port: debug additions ====']
if '(type su)' not in plat:
    add += ['(type su)', '(roletype r su)', '(typeattributeset domain (su))',
            '(typeattributeset mlstrustedsubject (su))', '(typeattributeset coredomain (su))']
add += ['(allow adbd self (process (setcurrent)))', '(allow adbd su (process (dyntransition)))']
add += ['(typepermissive su)'] + ['(typepermissive %s)' % d for d in domains if d != 'su']
open(sys.argv[2], 'w').write(plat.rstrip('\n') + '\n' + '\n'.join(add) + '\n')
print('domains made permissive:', len(domains))
