#!/usr/bin/env python3
"""Resolve resource names <-> ids in an APK's resources.arsc and patch simple values by name.
  arscname.py names <apk> 0xIDS...               -> print type/name for ids
  arscname.py patch <in> <out> type/name=val ...  -> patch every config of that name (prints old values)"""
import sys, struct, zipfile

def strpool(b, off):
    _, hs, size, count, scount, flags, sstart, _ = struct.unpack_from('<HHIIIIII', b, off)
    utf8 = flags & 0x100
    offs = struct.unpack_from('<%dI' % count, b, off + hs)
    out = []
    for o in offs:
        p = off + sstart + o
        if utf8:
            n = b[p]; p += 2 if n & 0x80 else 1
            n = b[p];
            if n & 0x80: n = ((n & 0x7f) << 8) | b[p + 1]; p += 2
            else: p += 1
            out.append(b[p:p + n].decode('utf8', 'replace'))
        else:
            n = struct.unpack_from('<H', b, p)[0]; p += 2
            if n & 0x8000: n = ((n & 0x7fff) << 16) | struct.unpack_from('<H', b, p)[0]; p += 2
            out.append(b[p:p + 2 * n].decode('utf-16le', 'replace'))
    return out

def entries(b):
    _, hsz, total = struct.unpack_from('<HHI', b, 0)
    off = hsz
    while off < total:
        ct, ch, cs = struct.unpack_from('<HHI', b, off)
        if ct == 0x0200:
            pid = struct.unpack_from('<I', b, off + 8)[0]
            tstr_off, _, kstr_off = struct.unpack_from('<III', b, off + 268)
            types = strpool(b, off + tstr_off); keys = strpool(b, off + kstr_off)
            p = off + ch
            while p < off + cs:
                t, hs, sz = struct.unpack_from('<HHI', b, p)
                if t == 0x0201:
                    tid = b[p + 8]; count, es = struct.unpack_from('<II', b, p + 12)
                    for i in range(count):
                        eo = struct.unpack_from('<I', b, p + hs + 4 * i)[0]
                        if eo == 0xFFFFFFFF: continue
                        e = p + es + eo
                        esz, ef, kidx = struct.unpack_from('<HHI', b, e)
                        voff = None
                        if not ef & 1: voff = e + esz + 4
                        yield (pid << 24) | (tid << 16) | i, types[tid - 1] + '/' + keys[kidx], voff
                p += sz
        off += cs

cmd = sys.argv[1]
if cmd == 'names':
    b = zipfile.ZipFile(sys.argv[2]).read('resources.arsc')
    want = {int(x, 16) for x in sys.argv[3:]}
    seen = set()
    for rid, name, voff in entries(b):
        if rid in want and rid not in seen:
            seen.add(rid); print('0x%08x %s' % (rid, name))
elif cmd == 'patch':
    zin = zipfile.ZipFile(sys.argv[2]); b = bytearray(zin.read('resources.arsc'))
    want = dict(s.split('=') for s in sys.argv[4:])
    n = 0
    for rid, name, voff in entries(bytes(b)):
        if name in want and voff is not None:
            old = struct.unpack_from('<i', b, voff)[0]
            struct.pack_into('<i', b, voff, int(want[name], 0)); n += 1
            print('%s (0x%08x): %d -> %s' % (name, rid, old, want[name]))
    print('patched', n)
    if n:
        zout = zipfile.ZipFile(sys.argv[3], 'w')
        for zi in zin.infolist():
            data = bytes(b) if zi.filename == 'resources.arsc' else zin.read(zi)
            ni = zipfile.ZipInfo(zi.filename, zi.date_time); ni.compress_type = zi.compress_type; ni.external_attr = zi.external_attr
            if zi.compress_type == zipfile.ZIP_STORED:
                ni.extra = b'\0' * ((-(zout.fp.tell() + 30 + len(zi.filename.encode()))) % 4)
            zout.writestr(ni, data)
        zout.close()
