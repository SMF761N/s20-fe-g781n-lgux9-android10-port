#!/usr/bin/env python3
"""Give LG daemons a domain: their domains/transitions live in LG's vendor policy, which isn't here.
usage: lgdomains.py <out.cil> --cil <all cil files...> --fc <file_contexts...> --rc <rc files/dirs...>
 - every `seclabel u:r:X:s0` in rc files whose X is undeclared -> declare X as permissive domain
 - every *_exec type used in file_contexts with no `typetransition init <exec> process` -> add domain + transition"""
import sys, os, re

cils, fcs, rcs, disk, mode = [], [], [], [], None
for a in sys.argv[2:]:
    if a in ('--cil', '--fc', '--rc', '--disk'):
        mode = a; continue
    {'--cil': cils, '--fc': fcs, '--rc': rcs, '--disk': disk}[mode].append(a)

text = '\n'.join(open(c, errors='replace').read() for c in cils)
declared = set(re.findall(r'\((?:type|typeattribute|typealias) (\S+?)\)', text))
trans_src = set(m.group(1) for m in re.finditer(r'\(typetransition init (\S+) process (\S+)\)', text))

def rc_files():
    for p in rcs:
        if os.path.isdir(p):
            for r, _, fs in os.walk(p):
                for f in fs:
                    if f.endswith('.rc'):
                        yield os.path.join(r, f)
        elif os.path.isfile(p):
            yield p

seclabels = set()
for f in rc_files():
    for m in re.finditer(r'^\s*seclabel\s+u:r:([A-Za-z0-9_.-]+):s0', open(f, errors='replace').read(), re.M):
        seclabels.add(m.group(1))

execs = set()
for f in fcs:
    for line in open(f, errors='replace'):
        m = re.search(r'u:object_r:([A-Za-z0-9_]+_exec):s0', line)
        if m:
            execs.add(m.group(1))

out = ['; ==== S20FE port: LG daemon domains (LG vendor policy not present) ====']
new_domains = set()
def domain(d):
    if d in declared or d in new_domains:
        return
    new_domains.add(d)
    out.extend(['(type %s)' % d, '(roletype r %s)' % d, '(typeattributeset domain (%s))' % d,
                '(typeattributeset mlstrustedsubject (%s))' % d, '(typepermissive %s)' % d])

for d in sorted(seclabels):
    domain(d)
added_trans = []
for e in sorted(execs):
    # AOSP/plat exec types without an init transition are deliberate (shell, dex2oat, su...): leave them
    if e in trans_src or e in declared:
        continue
    d = e[:-5]
    if e not in declared:
        out.extend(['(type %s)' % e, '(roletype object_r %s)' % e, '(typeattributeset exec_type (%s))' % e,
                    '(typeattributeset file_type (%s))' % e])
    domain(d)
    out.append('(typetransition init %s process %s)' % (e, d))
    added_trans.append(e)
# --disk: types actually labeled on the LG images (baked from LG vendor file_contexts) but undeclared here
disk_files = []
for f in disk:
    for t in open(f).read().split():
        if t in declared:
            continue
        if t.endswith('_exec'):
            out.extend(['(type %s)' % t, '(roletype object_r %s)' % t, '(typeattributeset exec_type (%s))' % t,
                        '(typeattributeset file_type (%s))' % t, '(typeattributeset system_file_type (%s))' % t])
            declared.add(t)
            domain(t[:-5])
            out.append('(typetransition init %s process %s)' % (t, t[:-5]))
            added_trans.append(t)
        else:
            out.extend(['(type %s)' % t, '(roletype object_r %s)' % t, '(typeattributeset file_type (%s))' % t,
                        '(typeattributeset system_file_type (%s))' % t])
            declared.add(t)
            disk_files.append(t)
print('disk file types declared:', disk_files)
open(sys.argv[1], 'w').write('\n'.join(out) + '\n')
print('seclabel domains:', sorted(d for d in seclabels if d in new_domains))
print('new domains:', len(new_domains), ' transitions added:', len(added_trans))
print('transitions:', ' '.join(added_trans))
