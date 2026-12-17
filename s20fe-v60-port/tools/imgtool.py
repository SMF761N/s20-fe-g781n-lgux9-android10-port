#!/usr/bin/env python3
"""Edit an ext4 image offline through debugfs (no root / loop mount needed).

  imgtool.py <img> put   <src> <dst> [mode] [uid] [gid] [label]   add or replace one file
  imgtool.py <img> tree  <srcdir> <dstdir> <spec.json>            copy a tree (spec: per-prefix mode/uid/gid/label)
  imgtool.py <img> mkdir <dst> [mode] [uid] [gid] [label]
  imgtool.py <img> cat   <path>                                   print file contents
  imgtool.py <img> exists <path>

Replacing an existing file keeps its mode/uid/gid/SELinux label unless they are given.
With 'tree', files that already exist in the image are left alone (the image's copy wins).
"""
import json, os, re, subprocess, sys, tempfile

def run_debugfs(img, cmds, write=False):
    with tempfile.NamedTemporaryFile('w', suffix='.cmd', delete=False) as f:
        f.write('\n'.join(cmds) + '\n')
        path = f.name
    try:
        args = ['debugfs'] + (['-w'] if write else []) + ['-f', path, img]
        p = subprocess.run(args, capture_output=True, text=True, errors='replace')
        return p.stdout, p.stderr
    finally:
        os.unlink(path)

def stat_many(img, paths):
    """return {path: dict(mode,uid,gid,label) or None}"""
    cmds = []
    for p in paths:
        cmds += ['stat "%s"' % p, 'ea_get "%s" security.selinux' % p]
    out, err = run_debugfs(img, cmds)
    blob = out + err
    res = {}
    # split on the echoed command lines
    chunks = re.split(r'^debugfs:\s+', blob, flags=re.M)
    cur = None
    for ch in chunks:
        m = re.match(r'(stat|ea_get) "([^"]+)"', ch)
        if not m:
            continue
        kind, p = m.group(1), m.group(2)
        if kind == 'stat':
            mm = re.search(r'Mode:\s+(\d+)', ch)
            if not mm or 'File not found' in ch:
                res[p] = None
                continue
            uid = re.search(r'User:\s+(\d+)', ch).group(1)
            gid = re.search(r'Group:\s+(\d+)', ch).group(1)
            typ = re.search(r'Type:\s+(\w+)', ch).group(1)
            res[p] = dict(mode=mm.group(1), uid=uid, gid=gid, type=typ, label=None)
        elif res.get(p):
            lm = re.search(r'=\s*"([^"\\]+)', ch)
            if lm:
                res[p]['label'] = lm.group(1)
    return res

def label_file(label):
    f = tempfile.NamedTemporaryFile('wb', suffix='.lbl', delete=False)
    f.write(label.encode() + b'\0')
    f.close()
    return f.name

TYPEBITS = {'regular': 0o100000, 'directory': 0o040000}

def put_cmds(src, dst, mode, uid, gid, label, exists):
    d, n = os.path.dirname(dst) or '/', os.path.basename(dst)
    cmds = ['cd "%s"' % d]
    if exists:
        cmds.append('rm "%s"' % n)
    cmds += ['write "%s" "%s"' % (src, n),
             'sif "%s" mode 0%o' % (n, 0o100000 | int(mode, 8)),
             'sif "%s" uid %s' % (n, uid), 'sif "%s" gid %s' % (n, gid)]
    tmp = None
    if label:
        tmp = label_file(label)
        cmds.append('ea_set -f "%s" "%s" security.selinux' % (tmp, n))
    return cmds, tmp

def mkdir_cmds(dst, mode, uid, gid, label):
    cmds = ['mkdir "%s"' % dst, 'sif "%s" mode 0%o' % (dst, 0o040000 | int(mode, 8)),
            'sif "%s" uid %s' % (dst, uid), 'sif "%s" gid %s' % (dst, gid)]
    tmp = None
    if label:
        tmp = label_file(label)
        cmds.append('ea_set -f "%s" "%s" security.selinux' % (tmp, dst))
    return cmds, tmp

def apply(img, cmds, tmps):
    out, err = run_debugfs(img, cmds, write=True)
    for t in tmps:
        if t:
            os.unlink(t)
    bad = [l for l in err.splitlines() if l.strip() and not l.startswith('debugfs ')
           and 'File not found by ext2_lookup' not in l]
    if bad:
        sys.stderr.write('\n'.join(bad[:20]) + '\n')

def ensure_dirs(img, dirs, mode='755', uid='0', gid='0', label=None):
    # include every ancestor so missing parents (e.g. /usr for /usr/idc) are created first
    full = set()
    for d in dirs:
        while d not in ('', '/'):
            full.add(d)
            d = os.path.dirname(d)
    dirs = sorted(full, key=lambda x: (x.count('/'), x))
    st = stat_many(img, dirs)
    cmds, tmps = [], []
    for d in dirs:
        if st.get(d) is None:
            # inherit label from the closest existing parent if none given
            c, t = mkdir_cmds(d, mode, uid, gid, label or parent_label(img, d))
            cmds += c; tmps.append(t)
    if cmds:
        apply(img, cmds, tmps)

def parent_label(img, path):
    """label of the closest existing ancestor (the image root included)"""
    p = os.path.dirname(path) or '/'
    while True:
        s = stat_many(img, [p]).get(p)
        if s and s['label']:
            return s['label']
        if p == '/':
            return None
        p = os.path.dirname(p) or '/'

def spec_for(rel, spec):
    """longest matching prefix rule"""
    best, blen = spec.get('*', {}), -1
    for k, v in spec.items():
        if k != '*' and rel.startswith(k) and len(k) > blen:
            best, blen = v, len(k)
    return best

def main():
    img, op = sys.argv[1], sys.argv[2]
    a = sys.argv[3:]
    if op == 'cat':
        out, _ = run_debugfs(img, ['cat "%s"' % a[0]])
        sys.stdout.write(re.sub(r'^debugfs:.*\n', '', out, count=1))
    elif op == 'exists':
        sys.exit(0 if stat_many(img, [a[0]]).get(a[0]) else 1)
    elif op == 'mkdir':
        mode, uid, gid, label = (a[1:] + [None] * 4)[:4]
        ensure_dirs(img, [a[0]], mode or '755', uid or '0', gid or '0', label)
    elif op == 'put':
        src, dst = a[0], a[1]
        mode, uid, gid, label = (a[2:] + [None] * 4)[:4]
        ensure_dirs(img, [os.path.dirname(dst)])
        old = stat_many(img, [dst]).get(dst)
        if old:
            mode = mode or '%o' % (int(old['mode'], 8) & 0o7777)
            uid, gid, label = uid or old['uid'], gid or old['gid'], label or old['label']
        cmds, t = put_cmds(src, dst, mode or '644', uid or '0', gid or '0', label, bool(old))
        apply(img, cmds, [t])
    elif op == 'tree':
        srcdir, dstdir, spec = a[0], a[1].rstrip('/'), json.load(open(a[2]))
        files = []
        for r, _, fs in os.walk(srcdir):
            for f in fs:
                rel = os.path.relpath(os.path.join(r, f), srcdir).replace(os.sep, '/')
                files.append(rel)
        dsts = [dstdir + '/' + rel for rel in files]
        ensure_dirs(img, [os.path.dirname(d) for d in dsts])
        st = stat_many(img, dsts)
        cmds, tmps, added, kept = [], [], 0, 0
        for rel, dst in zip(sorted(files), sorted(dsts)):
            if st.get(dst):
                kept += 1
                continue
            s = spec_for(rel, spec)
            c, t = put_cmds(os.path.join(srcdir, rel), dst, s.get('mode', '644'), s.get('uid', '0'),
                            s.get('gid', '0'), s.get('label'), False)
            cmds += c; tmps.append(t); added += 1
        if cmds:
            apply(img, cmds, tmps)
        print('tree %s -> %s: added %d, kept existing %d' % (srcdir, dstdir, added, kept))
    else:
        sys.exit('unknown op ' + op)

if __name__ == '__main__':
    main()
