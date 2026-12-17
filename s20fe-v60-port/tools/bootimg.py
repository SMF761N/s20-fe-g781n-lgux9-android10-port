#!/usr/bin/env python3
"""Android boot image (header v0-v2) unpack / repack.
  bootimg.py unpack <boot.img> <dir>        -> kernel, ramdisk, second, recovery_dtbo, dtb, header.json, tail
  bootimg.py repack <dir> <out.img>         (uses files in dir, header.json for fields)
"""
import sys, os, struct, json, hashlib

def pad(n, p): return (n + p - 1) // p * p

def unpack(img, d):
    os.makedirs(d, exist_ok=True)
    b = open(img, 'rb').read()
    assert b[:8] == b'ANDROID!', 'not a boot image'
    (ks, ka, rs, ra, ss, sa, ta, ps, hv, osv) = struct.unpack_from('<10I', b, 8)
    name = b[48:64]; cmd = b[64:576]; idb = b[576:608]; xcmd = b[608:1632]
    h = dict(kernel_addr=ka, ramdisk_addr=ra, second_addr=sa, tags_addr=ta, page_size=ps, header_version=hv,
             os_version=osv, name=name.hex(), cmdline=cmd.hex(), extra_cmdline=xcmd.hex())
    rdo_s = 0; dtb_s = 0
    if hv >= 1:
        rdo_s, rdo_off, hsz = struct.unpack_from('<IQI', b, 1632)
        h['header_size'] = hsz
    if hv >= 2:
        dtb_s, dtb_a = struct.unpack_from('<IQ', b, 1648)
        h['dtb_addr'] = dtb_a
    off = ps
    sections = [('kernel', ks), ('ramdisk', rs), ('second', ss), ('recovery_dtbo', rdo_s), ('dtb', dtb_s)]
    for nm, sz in sections:
        open(os.path.join(d, nm), 'wb').write(b[off:off + sz])
        off += pad(sz, ps)
    open(os.path.join(d, 'tail'), 'wb').write(b[off:])  # e.g. SEANDROIDENFORCE / AVB footer area
    h['orig_size'] = len(b)
    json.dump(h, open(os.path.join(d, 'header.json'), 'w'), indent=1)
    print(json.dumps({k: (v if not isinstance(v, str) or len(v) < 40 else bytes.fromhex(v).split(b'\0')[0].decode(errors='replace')) for k, v in h.items()}, indent=1))
    print({nm: sz for nm, sz in sections}, 'tail', len(b) - off)

def repack(d, out, keep_tail=True):
    h = json.load(open(os.path.join(d, 'header.json')))
    rd = lambda n: open(os.path.join(d, n), 'rb').read() if os.path.exists(os.path.join(d, n)) else b''
    k, r, s, rdo, dtb = rd('kernel'), rd('ramdisk'), rd('second'), rd('recovery_dtbo'), rd('dtb')
    ps = h['page_size']; hv = h['header_version']
    hdr = b'ANDROID!' + struct.pack('<10I', len(k), h['kernel_addr'], len(r), h['ramdisk_addr'], len(s), h['second_addr'],
                                    h['tags_addr'], ps, hv, h['os_version'])
    sha = hashlib.sha1()
    for x in (k, r, s) + ((rdo,) if hv >= 1 else ()) + ((dtb,) if hv >= 2 else ()):
        sha.update(x); sha.update(struct.pack('<I', len(x)))
    hdr += bytes.fromhex(h['name']) + bytes.fromhex(h['cmdline']) + sha.digest().ljust(32, b'\0') + bytes.fromhex(h['extra_cmdline'])
    if hv >= 1:
        rdo_off = 0
        if rdo:
            rdo_off = ps + pad(len(k), ps) + pad(len(r), ps) + pad(len(s), ps)
        hdr += struct.pack('<IQI', len(rdo), rdo_off, h['header_size'])
    if hv >= 2:
        hdr += struct.pack('<IQ', len(dtb), h['dtb_addr'])
    o = hdr.ljust(ps, b'\0')
    for x in (k, r, s, rdo, dtb):
        o += x.ljust(pad(len(x), ps), b'\0')
    tail = rd('tail') if keep_tail else b''
    # keep only meaningful samsung marker from tail (strip AVB footer / zero padding)
    if tail.startswith(b'SEANDROIDENFORCE'):
        o += b'SEANDROIDENFORCE'
    o = o.ljust(max(len(o), 0), b'\0')
    open(out, 'wb').write(o)
    print('wrote', out, len(o), 'orig', h['orig_size'])

if __name__ == '__main__':
    if sys.argv[1] == 'unpack': unpack(sys.argv[2], sys.argv[3])
    else: repack(sys.argv[2], sys.argv[3])
