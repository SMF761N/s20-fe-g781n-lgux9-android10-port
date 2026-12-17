#!/usr/bin/env python3
"""Android LP (super) metadata tool. raw (non-sparse) images only.
  lp.py info <super.img>
  lp.py unpack <super.img> <outdir>
  lp.py make <out.img> <device_size> <metadata_size> <group_name>:<group_max> <name>=<img>[:<group>] ...
"""
import sys, os, struct, hashlib, json

GEOM_MAGIC = 0x616c4467
HDR_MAGIC = 0x414C5030
RESERVED = 4096
GEOM_SIZE = 4096
SECTOR = 512

def parse(path):
    f = open(path, 'rb')
    f.seek(RESERVED)
    g = f.read(GEOM_SIZE)
    magic, struct_size = struct.unpack_from('<II', g)
    assert magic == GEOM_MAGIC, hex(magic)
    meta_max, slot_count, lbs = struct.unpack_from('<III', g, 40)
    f.seek(RESERVED + GEOM_SIZE * 2)
    h = f.read(256)
    hm, major, minor, hsize = struct.unpack_from('<IHHI', h)
    assert hm == HDR_MAGIC
    tables_size, = struct.unpack_from('<I', h, 44)
    descs = [struct.unpack_from('<III', h, 80 + i * 12) for i in range(4)]
    flags = struct.unpack_from('<I', h, 128)[0] if hsize >= 132 else 0
    f.seek(RESERVED + GEOM_SIZE * 2 + hsize)
    t = f.read(tables_size)
    def tab(i):
        off, n, es = descs[i]
        return [t[off + k * es: off + (k + 1) * es] for k in range(n)]
    parts = []
    for e in tab(0):
        name = e[:36].split(b'\0')[0].decode()
        attr, fe, ne, gi = struct.unpack_from('<IIII', e, 36)
        parts.append(dict(name=name, attr=attr, fe=fe, ne=ne, group=gi))
    extents = [struct.unpack_from('<QIQI', e) for e in tab(1)]
    groups = []
    for e in tab(2):
        groups.append(dict(name=e[:36].split(b'\0')[0].decode(), flags=struct.unpack_from('<I', e, 36)[0],
                           max=struct.unpack_from('<Q', e, 40)[0]))
    bdevs = []
    for e in tab(3):
        fls, al, alo, size = struct.unpack_from('<QIIQ', e)
        bdevs.append(dict(first_logical_sector=fls, alignment=al, alignment_offset=alo, size=size,
                          name=e[24:60].split(b'\0')[0].decode()))
    return f, dict(version=f'{major}.{minor}', meta_max=meta_max, slots=slot_count, lbs=lbs, hflags=flags,
                   parts=parts, extents=extents, groups=groups, bdevs=bdevs)

def info(path):
    f, m = parse(path)
    for p in m['parts']:
        ex = m['extents'][p['fe']:p['fe'] + p['ne']]
        p['size'] = sum(e[0] for e in ex) * SECTOR
    print(json.dumps({k: v for k, v in m.items() if k != 'extents'}, indent=1))

def unpack(path, out):
    f, m = parse(path)
    os.makedirs(out, exist_ok=True)
    for p in m['parts']:
        ex = m['extents'][p['fe']:p['fe'] + p['ne']]
        if not ex:
            continue
        with open(os.path.join(out, p['name'] + '.img'), 'wb') as o:
            for nsec, ttype, tdata, src in ex:
                if ttype == 0:
                    f.seek(tdata * SECTOR); rem = nsec * SECTOR
                    while rem:
                        b = f.read(min(rem, 64 << 20)); o.write(b); rem -= len(b)
                else:
                    o.seek(nsec * SECTOR, 1); o.truncate()
        print(p['name'], os.path.getsize(os.path.join(out, p['name'] + '.img')))

def make(out, dev_size, meta_size, groupspec, partspecs, super_name='super'):
    dev_size = int(dev_size); meta_size = int(meta_size)
    gname, gmax = groupspec.split(':')
    groups = [dict(name='default', flags=0, max=0), dict(name=gname, flags=0, max=int(gmax))]
    align = 1024 * 1024
    slots = 2
    first_data = RESERVED + 2 * GEOM_SIZE + 2 * slots * meta_size
    first_data = (first_data + align - 1) // align * align
    cur = first_data
    parts, extents, layout = [], [], []
    for spec in partspecs:
        name, img = spec.split('=', 1)
        size = os.path.getsize(img)
        asz = (size + 4095) // 4096 * 4096
        parts.append((name, 1, len(extents), 1, 1))  # attr READONLY
        extents.append((asz // SECTOR, 0, cur // SECTOR, 0))
        layout.append((img, cur, size))
        cur += (asz + align - 1) // align * align
    used = sum(e[0] for e in extents) * SECTOR
    assert used <= int(gmax), f'group overflow {used} > {gmax}'
    assert cur <= dev_size, f'device overflow {cur} > {dev_size}'
    pt = b''.join(n.encode().ljust(36, b'\0') + struct.pack('<IIII', a, fe, ne, gi) for n, a, fe, ne, gi in parts)
    et = b''.join(struct.pack('<QIQI', *e) for e in extents)
    gt = b''.join(g['name'].encode().ljust(36, b'\0') + struct.pack('<IQ', g['flags'], g['max']) for g in groups)
    bt = struct.pack('<QIIQ', first_data // SECTOR, align, 0, dev_size) + super_name.encode().ljust(36, b'\0') + struct.pack('<I', 0)
    tables = pt + et + gt + bt
    hsize = 128
    descs = [(0, len(parts), 52), (len(pt), len(extents), 24), (len(pt) + len(et), len(groups), 48),
             (len(pt) + len(et) + len(gt), 1, 64)]
    def header():
        h = struct.pack('<IHHI', HDR_MAGIC, 10, 0, hsize) + b'\0' * 32 + struct.pack('<I', len(tables)) + hashlib.sha256(tables).digest()
        for d in descs:
            h += struct.pack('<III', *d)
        assert len(h) == hsize
        c = hashlib.sha256(h).digest()
        return h[:12] + c + h[44:]
    hdr = header()
    meta = (hdr + tables).ljust(meta_size, b'\0')
    assert len(hdr + tables) <= meta_size
    geom = struct.pack('<II', GEOM_MAGIC, 52) + b'\0' * 32 + struct.pack('<III', meta_size, slots, 4096)
    geom = geom[:8] + hashlib.sha256(geom).digest() + geom[40:]
    geom = geom.ljust(GEOM_SIZE, b'\0')
    with open(out, 'wb') as o:
        o.truncate(dev_size)
        o.seek(RESERVED); o.write(geom); o.write(geom)
        for i in range(slots * 2):
            o.write(meta)
        for img, off, size in layout:
            o.seek(off)
            with open(img, 'rb') as i:
                while True:
                    b = i.read(64 << 20)
                    if not b: break
                    o.write(b)
    print('super built', out, 'used', used, 'data_end', cur)

if __name__ == '__main__':
    c = sys.argv[1]
    if c == 'info': info(sys.argv[2])
    elif c == 'unpack': unpack(sys.argv[2], sys.argv[3])
    elif c == 'make': make(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5], sys.argv[6:])
