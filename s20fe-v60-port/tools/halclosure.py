#!/usr/bin/env python3
"""Plan a bulk port of LG vendor HAL services (vendor.lge.* / vendor.gnd.*) onto the Samsung vendor.

usage: halclosure.py <lg_vendor_root> <sam_vendor_root> <system_root> <out_dir> [--exclude REGEX]

For every LG HAL service binary it resolves the NEEDED closure: libraries found in the
system (VNDK/LLNDK) or Samsung vendor are reused, missing ones are taken from the LG vendor.
Writes into out_dir:
  files.txt     paths (relative to the LG vendor root) to copy into the Samsung vendor
  lge_hals.rc   the LG init service blocks, forced into the permissive su domain
  lge_hals.xml  VINTF manifest fragment for the ported HAL packages
  plan.txt      summary
--exclude drops services whose binary name matches REGEX (and their manifest entries).
"""
import os, re, subprocess, sys, xml.etree.ElementTree as ET

args = sys.argv[1:]
exclude = None
if '--exclude' in args:
    i = args.index('--exclude'); exclude = re.compile(args[i + 1]); del args[i:i + 2]
LG, SAM, SYS, OUT = args[:4]
os.makedirs(OUT, exist_ok=True)
PREFIX = ('vendor.lge.', 'vendor.gnd.')

def needed(path):
    o = subprocess.run(['readelf', '-d', path], capture_output=True, text=True).stdout
    return re.findall(r'\(NEEDED\).*\[(.+?)\]', o)

def is_elf64(path):
    with open(path, 'rb') as f:
        h = f.read(5)
    return h[:4] == b'\x7fELF' and h[4] == 2

def libdirs(root, bits):
    l = 'lib64' if bits == 64 else 'lib'
    return [os.path.join(root, l), os.path.join(root, l, 'hw'), os.path.join(root, l, 'egl')]

sys_dirs = {64: [os.path.join(SYS, 'system/lib64'), os.path.join(SYS, 'system/lib64/vndk-29'),
                 os.path.join(SYS, 'system/lib64/vndk-sp-29'), os.path.join(SYS, 'system/apex/com.android.runtime.release/lib64')],
            32: [os.path.join(SYS, 'system/lib'), os.path.join(SYS, 'system/lib/vndk-29'), os.path.join(SYS, 'system/lib/vndk-sp-29')]}
LLNDK = {'libc.so', 'libm.so', 'libdl.so', 'liblog.so', 'libandroid_net.so', 'libvndksupport.so', 'libsync.so', 'libEGL.so',
         'libGLESv1_CM.so', 'libGLESv2.so', 'libGLESv3.so', 'libnativewindow.so', 'libvulkan.so', 'libmediandk.so',
         'libneuralnetworks.so', 'libbinder_ndk.so', 'libclang_rt.asan-aarch64-android.so', 'ld-android.so'}

def find_in(dirs, name):
    for d in dirs:
        p = os.path.join(d, name)
        if os.path.exists(p):
            return p
    return None

copy, missing, conflicts = set(), {}, set()

def resolve(elf, bits, chain):
    for n in needed(elf):
        if n in LLNDK or find_in(sys_dirs[bits], n):
            continue
        sp, lp = find_in(libdirs(SAM, bits), n), find_in(libdirs(LG, bits), n)
        if sp:
            if lp and not n.startswith(PREFIX):
                conflicts.add(n)  # same name on both sides: keep Samsung's
            continue
        if lp:
            rel = os.path.relpath(lp, LG)
            if rel not in copy:
                copy.add(rel)
                resolve(lp, bits, chain + [n])
        else:
            missing.setdefault(n, chain[-1])

def pkg_of(binary):  # vendor.lge.hardware.light@1.0-service -> vendor.lge.hardware.light
    return binary.split('@')[0]

services = sorted(f for f in os.listdir(os.path.join(LG, 'bin/hw')) if f.startswith(PREFIX))
svc_ok, svc_excluded = [], []
for s in services:
    if exclude and exclude.search(s):
        svc_excluded.append(s)
        continue
    p = os.path.join(LG, 'bin/hw', s)
    before = set(missing)
    resolve(p, 64 if is_elf64(p) else 32, [s])
    if set(missing) - before:
        print('SKIP %s: missing %s' % (s, ', '.join(sorted(set(missing) - before))))
        continue
    svc_ok.append(s)
    copy.add('bin/hw/' + s)

# interface / passthrough impl libraries of every LG HAL package
for bits, l in ((64, 'lib64'), (32, 'lib')):
    for sub in ('', 'hw'):
        d = os.path.join(LG, l, sub)
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if f.startswith(PREFIX) and f.endswith('.so'):
                rel = '/'.join(x for x in (l, sub, f) if x)
                if os.path.exists(os.path.join(SAM, rel)):
                    continue
                before = set(missing)
                resolve(os.path.join(LG, rel), bits, [f])
                if not set(missing) - before:
                    copy.add(rel)

# init: LG service blocks for the ported binaries, in the permissive su domain
rc = ['# ==== S20FE port: LG HAL services from the V60 vendor (LG vendor sepolicy absent -> permissive su domain) ====']
initdir = os.path.join(LG, 'etc/init')
for f in sorted(os.listdir(initdir)):
    fp = os.path.join(initdir, f)
    if not os.path.isfile(fp):
        continue
    for m in re.finditer(r'^service\s+(\S+)\s+(\S+)[^\n]*\n((?:[ \t]+[^\n]*\n?)*)', open(fp, errors='replace').read(), re.M):
        if os.path.basename(m.group(2)) in svc_ok:
            body = [ln for ln in m.group(3).splitlines() if ln.strip() and not ln.strip().startswith('seclabel')]
            rc += [m.group(0).splitlines()[0]] + body + ['    seclabel u:r:su:s0', '']
open(os.path.join(OUT, 'lge_hals.rc'), 'w').write('\n'.join(rc) + '\n')

# VINTF fragment
dropped = {pkg_of(s) for s in svc_excluded}
root = ET.parse(os.path.join(LG, 'etc/vintf/manifest.xml')).getroot()
man = ET.Element('manifest', version='1.0', type='device')
for hal in root.findall('hal'):
    n = hal.findtext('name') or ''
    if n.startswith(PREFIX) and n not in dropped:
        man.append(hal)
if hasattr(ET, 'indent'):
    ET.indent(man)
ET.ElementTree(man).write(os.path.join(OUT, 'lge_hals.xml'), encoding='unicode')

open(os.path.join(OUT, 'files.txt'), 'w').write('\n'.join(sorted(copy)) + '\n')
with open(os.path.join(OUT, 'plan.txt'), 'w') as f:
    f.write('services ported: %d of %d (excluded: %s)\n' % (len(svc_ok), len(services), ', '.join(svc_excluded) or '-'))
    f.write('\n'.join(svc_ok) + '\n')
    f.write('\nfiles copied from LG vendor: %d\n' % len(copy))
    f.write('same-name libs, Samsung copy kept: %s\n' % ', '.join(sorted(conflicts)))
    f.write('unresolved: %s\n' % (', '.join('%s<-%s' % kv for kv in sorted(missing.items())) or '-'))
print(open(os.path.join(OUT, 'plan.txt')).read().split('\n')[0], '| manifest hals:', len(man))
