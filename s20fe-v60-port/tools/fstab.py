#!/usr/bin/env python3
"""Strip AVB and file-encryption flags from a fstab. usage: fstab.py <in> <out>"""
import sys, re
out = []
for line in open(sys.argv[1]).read().split('\n'):
    if line.strip() and not line.lstrip().startswith('#'):
        cols = re.split(r'(\s+)', line)
        # cols: src sp mnt sp type sp opts sp flags ...
        if len(cols) >= 9:
            flags = cols[8].split(',')
            flags = [f for f in flags if not (f == 'avb' or f.startswith('avb=') or f.startswith('avb_keys=')
                                             or f.startswith('fileencryption=') or f.startswith('keydirectory='))]
            cols[8] = ','.join(flags) or 'defaults'
            line = ''.join(cols)
    out.append(line)
open(sys.argv[2], 'w').write('\n'.join(out))
