#!/usr/bin/env python3
"""Small Samsung image helpers.
  samimg.py hexpatch <file> <old-hex> <new-hex>   replace a byte pattern that must occur exactly once
  samimg.py dtbo-strip <in> <out>                 cut a DT table image to its own size (drops Samsung signature tail)
  samimg.py vbmeta-disable <in> <out>             set AVB flags = 3 (hashtree + verification disabled)
"""
import struct, sys

def hexpatch(path, old, new):
    b = bytearray(open(path, 'rb').read())
    old, new = bytes.fromhex(old), bytes.fromhex(new)
    assert len(old) == len(new)
    n = b.count(old)
    if n != 1:
        sys.exit('pattern %s found %d times (expected 1)' % (old.hex(), n))
    i = b.find(old)
    b[i:i + len(old)] = new
    open(path, 'wb').write(b)
    print('patched %s at 0x%x' % (old.hex(), i))

def dtbo_strip(src, dst):
    b = open(src, 'rb').read()
    assert b[:4] == bytes.fromhex('d7b7ab1e'), 'not a DT table image'
    total = struct.unpack('>I', b[4:8])[0]
    open(dst, 'wb').write(b[:total])
    print('dtbo: kept %d of %d bytes' % (total, len(b)))

def vbmeta_disable(src, dst):
    b = bytearray(open(src, 'rb').read())
    assert b[:4] == b'AVB0', 'not a vbmeta image'
    b[120:124] = struct.pack('>I', 3)
    open(dst, 'wb').write(b)
    print('vbmeta: flags=3 (rollback index %d kept)' % struct.unpack('>Q', b[112:120])[0])

cmd = sys.argv[1]
if cmd == 'hexpatch':
    hexpatch(*sys.argv[2:5])
elif cmd == 'dtbo-strip':
    dtbo_strip(*sys.argv[2:4])
elif cmd == 'vbmeta-disable':
    vbmeta_disable(*sys.argv[2:4])
else:
    sys.exit(__doc__)
