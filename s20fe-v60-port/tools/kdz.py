#!/usr/bin/env python3
"""Minimal LG KDZ (v3) / DZ extractor. Usage: kdz.py <file.kdz> list|extract <outdir> [part1,part2,...]"""
import sys, os, struct, zlib
try:
    from compression import zstd as _zstd
except ImportError:
    _zstd = None

DZ_MAGIC = 0x74189632
CH_MAGIC = 0x78951230
SECTOR = 4096

def find_dz(f):
    f.seek(8)
    for i in range(16):
        rec = f.read(272)
        name = rec[:256].split(b'\0')[0].lstrip(b'\x03')
        size, off = struct.unpack_from('<QQ', rec, 256)
        if name.endswith(b'.dz'):
            return name.decode(), size, off
    raise SystemExit('no dz record')

def chunks(f, dzoff, dzsize):
    f.seek(dzoff)
    hdr = f.read(512)
    assert struct.unpack_from('<I', hdr)[0] == DZ_MAGIC, 'bad dz magic'
    pos = dzoff + 512
    end = dzoff + dzsize
    while pos < end:
        f.seek(pos)
        h = f.read(512)
        if len(h) < 512 or struct.unpack_from('<I', h)[0] != CH_MAGIC:
            break
        slice_name = h[4:36].split(b'\0')[0].decode()
        file_name = h[36:100].split(b'\0')[0].decode()
        target_size, data_size = struct.unpack_from('<II', h, 100)
        target_addr, trim_count, device, crc, upid, is_sparse, is_ubi, part_start = struct.unpack_from('<8I', h, 124)
        yield dict(slice=slice_name, file=file_name, tsize=target_size, dsize=data_size,
                   addr=target_addr, trim=trim_count, dev=device, part_start=part_start,
                   data_off=pos + 512)
        pos += 512 + data_size

def decomp(data):
    if data[:4] == b'\x28\xb5\x2f\xfd':
        return _zstd.decompress(data)
    return zlib.decompress(data)

def main():
    kdz, mode = sys.argv[1], sys.argv[2]
    with open(kdz, 'rb') as f:
        name, size, off = find_dz(f)
        print('DZ:', name, size, off, file=sys.stderr)
        cl = list(chunks(f, off, size))
        if mode == 'list':
            parts = {}
            for c in cl:
                k = (c['dev'], c['slice'])
                p = parts.setdefault(k, [0, 0, c['part_start'], 0])
                p[0] += 1; p[1] += c['tsize']
                p[3] = max(p[3], (c['addr'] - c['part_start']) + c['trim'])
            for (dev, s), (n, ts, ps, ext) in parts.items():
                print(f'lun{dev} {s:24s} chunks={n:4d} data={ts/1048576:10.1f}MB extent={ext*SECTOR/1048576:10.1f}MB start={ps}')
            return
        out = sys.argv[3]; os.makedirs(out, exist_ok=True)
        want = set(sys.argv[4].split(',')) if len(sys.argv) > 4 else None
        handles = {}
        for c in cl:
            if want and c['slice'] not in want:
                continue
            fn = os.path.join(out, c['slice'] + '.img')
            if fn not in handles:
                handles[fn] = open(fn, 'wb')
            fo = handles[fn]
            f.seek(c['data_off'])
            d = decomp(f.read(c['dsize']))
            assert len(d) == c['tsize'], (c, len(d))
            fo.seek((c['addr'] - c['part_start']) * SECTOR)
            fo.write(d)
            end = (c['addr'] - c['part_start'] + c['trim']) * SECTOR
            if fo.tell() < end:
                fo.truncate(max(end, os.fstat(fo.fileno()).st_size))
        for fn, fo in handles.items():
            fo.close(); print(fn, os.path.getsize(fn), file=sys.stderr)

main()
