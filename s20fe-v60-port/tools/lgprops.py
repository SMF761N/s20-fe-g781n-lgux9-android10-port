#!/usr/bin/env python3
"""Collect the LG-specific properties (keys containing "lge") from the V60 vendor prop files
that the Samsung vendor does not define, applying overrides.

usage: lgprops.py <samsung_vendor_build.prop> <out.add> <overrides.prop> <lg_prop_file>...
"""
import sys

def keys_values(path):
    out = []
    for line in open(path, errors='replace'):
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            k, v = line.split('=', 1)
            out.append((k.strip(), v))
    return out

sam, dst, overrides = sys.argv[1], sys.argv[2], sys.argv[3]
sam_keys = {k for k, _ in keys_values(sam)}
ovr = dict(keys_values(overrides))
seen, lines = set(), []
for f in sys.argv[4:]:
    for k, v in keys_values(f):
        if 'lge' not in k or k in seen or k in sam_keys:
            continue
        seen.add(k)
        lines.append('%s=%s' % (k, ovr.get(k, v)))
with open(dst, 'w') as o:
    o.write('\n# ==== S20FE port: LG feature props imported from V60 vendor (build.prop/default.prop/odm) ====\n')
    o.write('\n'.join(lines) + '\n')
print('lg props: %d (overrides applied: %s)' % (len(lines), ', '.join(k for k in ovr if k in seen) or '-'))
