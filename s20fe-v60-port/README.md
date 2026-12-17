# s20fe-v60-port

Ports the **LG V60 ThinQ (LM-V600) Android 10** system to the **Samsung Galaxy S20 FE 5G (SM-G781N, Snapdragon 865)**.
The two phones share the same SoC (SM8250), so the LG system/product run on the Samsung kernel and vendor, with a translation layer for the LG-only parts.

> ⚠️ This repository contains **only scripts and configuration**. LG/Samsung firmware binaries are not included; the build extracts them from firmware files you provide yourself.
> Unlocked-bootloader only. This is an experimental port for porting and debugging (adb root, every SELinux domain permissive).

## Status
| Works | Untested / not working |
|---|---|
| Boot, LG launcher/setup wizard, touch, Bluetooth (real MAC), power menu, screen on/off, MTP, adb root | NFC (crash loop), calls/data, camera, fingerprint, A2DP, sensors |

For how each problem was solved, see [docs/PORTING_NOTES.md](docs/PORTING_NOTES.md).

## Requirements
- Linux or WSL2 (no root needed)
- `python3` (3.10+; LG KDZs with zstd chunks need 3.14+ for `compression.zstd`), `e2fsprogs` (debugfs, e2fsck, resize2fs), `android-sdk-libsparse-utils` (simg2img, img2simg), `lz4`, `unzip`, `binutils` (readelf), `gzip`
  ```sh
  sudo apt install python3 e2fsprogs android-sdk-libsparse-utils lz4 unzip binutils
  ```
- About 60 GB of free disk space

## Firmware
| Option | File | Used for |
|---|---|---|
| `--kdz` | LG V60 `V600TM10q_00_OPEN_CA_OP_0723.kdz` | system, product, LG vendor (HALs/props) |
| `--atj5` | Samsung SM-G781N `G781NKSU1ATJ5` (Android 10) zip or AP tar | vendor, odm, first-stage ramdisk |
| `--gyj1` | Samsung SM-G781N `G781NKSSDGYJ1` (Android 13) zip or AP tar | kernel/dtb, dtbo, vbmeta |

If you already extracted the V60 images, use `--v60-dir DIR` (with `system_a.img product_a.img vendor_a.img`) instead of `--kdz`.

## Build
```sh
scripts/build.sh --kdz  V600TM10q_00_OPEN_CA_OP_0723.kdz \
                 --atj5 SAMFW.COM_SM-G781N_KOO_G781NKSU1ATJ5_fac.zip \
                 --gyj1 SAMFW.COM_SM-G781N_KOO_G781NKSSDGYJ1_fac.zip \
                 --work ~/s20build --out ./out
```
Output: `out/AP_S20FE_V60port_YYYYMMDD.tar.md5`
Stages: `extract → selinux → system → product → vendor → boot → pack`. To restart from a specific stage, use `--from vendor` (extraction is cached).

### Reproducibility check
The output of this script was compared against the partitions dumped from the device that was verified working (v3), using `tools/imgmanifest.py` (content md5, mode, owner, SELinux label for every file):
- boot / dtbo / vbmeta: byte-identical
- system (4119 files), odm: identical
- product: identical except one RRO label (the build keeps the original image's label)
- vendor: the same 41 init services and the same 43 VINTF HALs. Differences are only comments, permission cleanups, and merging rc/xml files into one

When running `imgmanifest.py` on large images, point `TMPDIR` at disk (it extracts the whole image).

## Flashing
1. Unlock the bootloader (the device must be on GYJ1 or a newer binary)
2. Download mode → Odin → put the tar in **AP** only (leave BL, CP, and CSC empty)
3. For a first install: recovery → **Wipe data/factory reset** (FBE is turned off)
4. After booting: `adb shell id` → `uid=0(root) context=u:r:su:s0`

To restore stock: flash the full GYJ1 firmware (BL/AP/CP/CSC) with Odin.

## Layout
```
scripts/build.sh            whole pipeline (one function per stage)
config/port.conf            partition sizes, super layout, kernel patch, excluded HALs
config/*.txt|*.append|*.prop LG AIDs, seapp, prop overrides, SELinux types
overlay/                    files we wrote (vendor rc/idc/script, ramdisk adb_debug.prop)
tools/                      KDZ, LP(super), boot.img, cpio, resources.arsc, ext4 (debugfs) image editing, sepolicy generators
device-tools/               on-device diagnostic scripts (adb push, then sh)
docs/PORTING_NOTES.md       symptom → cause → fix records
```

### What tools/ does
| Tool | Purpose |
|---|---|
| `kdz.py` | Extract partitions from an LG KDZ (v3) |
| `lp.py` | Android dynamic partition (super) metadata: info / unpack / make |
| `bootimg.py`, `cpio.py` | boot.img v0–v2 unpack/repack, ramdisk cpio editing |
| `imgtool.py` | Add/replace files and dirs in an ext4 image without root (via debugfs, keeps mode/uid/gid/SELinux label) |
| `imgmanifest.py` | List every file in an image (mode/owner/label/md5), for comparing builds |
| `arscname.py` | Patch integer/bool values in an APK's resources.arsc by resource name |
| `gensel.py`, `missing_types.py`, `lgdomains.py`, `selcheck.py` | Generate the LG system + Samsung vendor policy (permissive, LG types/domains), check for undeclared symbols |
| `halclosure.py` | LG HAL service dependency closure → file list / rc / VINTF fragment |
| `lgprops.py`, `fstab.py`, `samimg.py` | LG prop import, fstab AVB/FBE removal, kernel hex patch / dtbo / vbmeta |

## Credits / license
- Debug ramdisk (`force_debuggable`): AOSP mechanism
- DEFEX kernel patch pattern: same pattern Magisk uses
