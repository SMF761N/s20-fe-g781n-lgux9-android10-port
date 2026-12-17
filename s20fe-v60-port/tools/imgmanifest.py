#!/usr/bin/env python3
"""List every file of an ext4 image with type, mode, uid, gid, SELinux label and md5.
Use it to compare two builds:   imgmanifest.py a.img > a.tsv; imgmanifest.py b.img > b.tsv; diff a.tsv b.tsv
usage: imgmanifest.py <img> [--no-md5]"""
import hashlib, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from imgtool import stat_many

img = sys.argv[1]
with tempfile.TemporaryDirectory() as tmp:
    subprocess.run(['debugfs', '-R', 'rdump / %s' % tmp, img], capture_output=True)
    paths = []
    for r, ds, fs in os.walk(tmp):
        for n in ds + fs:
            paths.append(os.path.join(r, n))
    rel = {p: '/' + os.path.relpath(p, tmp) for p in paths}
    st = {}
    items = sorted(rel.values())
    for i in range(0, len(items), 2000):
        st.update(stat_many(img, items[i:i + 2000]))
    for p in sorted(paths, key=lambda x: rel[x]):
        r = rel[p]
        s = st.get(r) or {}
        md5 = '-'
        if '--no-md5' not in sys.argv and os.path.isfile(p) and not os.path.islink(p):
            h = hashlib.md5()
            with open(p, 'rb') as f:
                for b in iter(lambda: f.read(1 << 20), b''):
                    h.update(b)
            md5 = h.hexdigest()
        elif os.path.islink(p):
            md5 = '->' + os.readlink(p)
        print('\t'.join([r, s.get('type', '?'), s.get('mode', '?'), s.get('uid', '?'), s.get('gid', '?'),
                         s.get('label') or '-', md5]))
