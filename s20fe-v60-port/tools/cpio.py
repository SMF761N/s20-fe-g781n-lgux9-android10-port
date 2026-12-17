#!/usr/bin/env python3
"""newc cpio in-memory editor.
  cpio.py ls <in.cpio>
  cpio.py cat <in.cpio> <path>
  cpio.py edit <in.cpio> <out.cpio> [add:<path>:<mode-octal>:<srcfile>] [rm:<path>] ...
"""
import sys

def parse(b):
    ents = []; o = 0
    while True:
        assert b[o:o + 6] in (b'070701', b'070702'), (o, b[o:o + 6])
        f = [int(b[o + 6 + i * 8: o + 14 + i * 8], 16) for i in range(13)]
        ns = f[11]; fs = f[6]
        name = b[o + 110: o + 110 + ns - 1].decode()
        o2 = (o + 110 + ns + 3) & ~3
        data = b[o2:o2 + fs]
        o = (o2 + fs + 3) & ~3
        if name == 'TRAILER!!!': break
        ents.append(dict(name=name, ino=f[0], mode=f[1], uid=f[2], gid=f[3], nlink=f[4], mtime=f[5],
                         dmaj=f[7], dmin=f[8], rmaj=f[9], rmin=f[10], data=data))
    return ents

def build(ents):
    out = bytearray()
    def ent(e, ino):
        n = e['name'].encode() + b'\0'
        h = b'070701' + b''.join(b'%08X' % v for v in (ino, e['mode'], e['uid'], e['gid'], e['nlink'], e['mtime'],
              len(e['data']), e['dmaj'], e['dmin'], e['rmaj'], e['rmin'], len(n), 0))
        out.extend(h + n)
        while len(out) % 4: out.append(0)
        out.extend(e['data'])
        while len(out) % 4: out.append(0)
    for i, e in enumerate(ents):
        ent(e, 300000 + i)
    ent(dict(name='TRAILER!!!', mode=0, uid=0, gid=0, nlink=1, mtime=0, dmaj=0, dmin=0, rmaj=0, rmin=0, data=b''), 0)
    return bytes(out)

if __name__ == '__main__':
    c = sys.argv[1]; ents = parse(open(sys.argv[2], 'rb').read())
    if c == 'ls':
        for e in ents: print('%06o %d:%d %8d %s' % (e['mode'], e['uid'], e['gid'], len(e['data']), e['name']))
    elif c == 'cat':
        sys.stdout.buffer.write(next(e for e in ents if e['name'] == sys.argv[3])['data'])
    elif c == 'edit':
        for op in sys.argv[4:]:
            if op.startswith('rm:'):
                p = op[3:]; ents = [e for e in ents if e['name'] != p and not e['name'].startswith(p + '/')]
            elif op.startswith('add:'):
                _, p, mode, src = op.split(':', 3)
                mode = int(mode, 8)
                data = open(src, 'rb').read() if src else b''
                ents = [e for e in ents if e['name'] != p]
                ents.append(dict(name=p, mode=mode, uid=0, gid=0, nlink=1, mtime=0, dmaj=0, dmin=0, rmaj=0, rmin=0, data=data))
        ents.sort(key=lambda e: e['name'])
        open(sys.argv[3], 'wb').write(build(ents))
