# Porting notes: LG V60 (Android 10) system on Galaxy S20 FE (SM-G781N)

These are the problems found while bringing up the port on a real device, why each happened, and where each fix lives in this repository.

## Basic layout

| Partition | Source | Why |
|---|---|---|
| BL/CP | Whatever is on the device (GYJ1, binary D) | Samsung binaries can't be downgraded |
| boot | **GYJ1** kernel 4.19.113 + dtb, **ATJ5** first-stage ramdisk | The ATJ5 kernel's touch driver doesn't support this unit's touch IC (ZT7650M) |
| dtbo / vbmeta | GYJ1 | Paired with the kernel / rollback index. vbmeta flags=3 |
| vendor / odm | Samsung **ATJ5** (Android 10, VNDK 29) | Must have the same VNDK version as the system (A10). GYJ1's A13 vendor is a no-go |
| system / product | LG V60 | The target of the port |

The Treble boundary (system=LG A10 ↔ vendor=Samsung A10) lines up, so the LG framework runs on top of Samsung's HALs. Anything that **existed only in the LG vendor** (LG HALs, LG sepolicy, LG props, LG uids, and so on) is missing, which caused most of the bugs below.

## Bugs fixed (in the order they were found)

| # | Symptom | Cause | Fix | Location |
|---|---|---|---|---|
| 1 | Hangs at the boot animation, no adb | Samsung vendor `default.prop` overrides `persist.sys.usb.config=mtp,conn_gadget` (no adb), and `sys.usb.configfs` never gets set | `mtp,adb` + `on boot setprop sys.usb.configfs 1` | `stage_vendor`, `overlay/vendor/etc/init/s20port.rc`, `overlay/ramdisk/adb_debug.prop` |
| 2 | system_server crash loop → RescueParty → recovery | LG service/prop labels are defined only in LG's vendor policy (invalid contexts → denied even when permissive) | Declare 31 types (`missing_types.py`), turn off RescueParty | `stage_selinux`, `prop.default` |
| 3 | system_server: `IBootProperty` NoSuchElement | AudioService calls an LG-only HAL | Port the LG HALs wholesale (`halclosure.py`) | `stage_vendor` |
| 4 | Every app process dies (`setgroups EINVAL`) | No LG OEM AIDs (vendor_lgapps …) | Add 6 to `/vendor/etc/group,passwd` | `config/lg_aids.txt` |
| 5 | SystemUI `Optional.get` | No LG feature props | Import 165 `*lge*` props (multi_display=false) | `tools/lgprops.py`, `config/lg_prop_overrides.prop` |
| 6 | Phone: `RIL cannot be cast to LgeRIL` | LG telephony component injection comes from a vendor RRO | `TelephonyResCommon.apk` → vendor/overlay | `stage_vendor` |
| 7 | USB function `conn_gadget` throws | The LG framework only knows AOSP function names | `persist.sys.usb.config=mtp,adb` | same as 1 |
| 8 | system_server watchdog (wallpaper lock) | LG DRM client waits forever on the `lgdrm` service; the daemon's domain/transition lived in LG vendor policy | Declare 26 LG exec types + domains + init transitions (permissive) | `tools/lgdomains.py`, `config/lg_undeclared_types.txt` |
| 9 | LGSystemServer crash | Missing `liblistenjni.so` | Copy from the LG vendor + `public.libraries.txt` | `stage_vendor` |
| 10 | No touch at all (kernel) | ATJ5 driver doesn't support ZT7650M (checksum read fails) | GYJ1 kernel/dtbo (its driver restores the IC firmware automatically) | `stage_boot` |
| 11 | Touches reach the app but buttons don't respond | LG `BezellessGripSuppressionFilter` classifies Samsung contact sizes as grip | `config_grip_filter_version=0` + IDC with size 0 | `LGE_RES_PATCH`, `overlay/vendor/usr/idc` |
| 12 | Bluetooth SIGSEGV (`bluetooth_load_bdaddress`) | Stack dereferences the LG `ftmitem` HAL without a null check | Port the ftmitem HAL (no ftm partition, so it never writes), BT MAC from efs → `persist.service.bdroid.bdaddr` | `s20port.rc`, `s20port_btaddr.sh` |
| 13 | system_server dies on screen off | LG AOD brightness animation reads `panel0-backlight-ex` (not on Samsung) → -1 → `setDisplayBrightness(-1/255)` | `config_aod_display_type=0` (lge-res + product RRO) | `LGE_RES_PATCH` |
| 14 | system_server dies on the power menu | LG Immersion vibrator `IVibratorEx` missing | Port the LG vibrator HAL (timed_output backend) | `HAL_EXCLUDE` (no longer excluded) |
| 15 | App Update / Media Server crash | No seapp entry for LG OEM uids (5000, 5903 …) | Add `user=VENDOR_*` lines | `config/vendor_seapp_contexts.append` |
| 16 | ADB works, MTP doesn't | MtpServer opens `/dev/mtp_usb`, the Samsung driver creates `/dev/usb_mtp_gadget` | `on early-boot symlink` | `s20port.rc` |

## Known problems
- **NFC**: The LG NFC stack can't find a config for the Samsung NFC chip → `com.android.nfc` crash-loops (`Check failed: config_path != ""`). It's a persistent app, so `pm disable` doesn't stop it.
- Untested: calls/data (A13 modem + A10 RIL), camera, fingerprint, A2DP audio, sensors.
- Disabled LG features: AOD, grip suppression, Dual Screen (multi_display).
- Excluded LG HALs: `biometrics.fingerprint`, `light` (they also take over AOSP HALs), `securefuse`, `lgatcmd` (fuses / modem AT).

## Security / debugging notes
- The debug ramdisk (`force_debuggable`) gives adb root, and every SELinux domain is permissive. Only for porting/debugging.
- The policy is compiled by init with secilc on every boot (the precompiled hash never matches), so boot is a little slower.
- Keep `/system` **read-only during normal use**: LG telephony injection only loads the jar from a read-only FS.

## On-device debugging tips (`device-tools/`)
- `status.sh` (boot status, crash counts), `diag.sh`, `jstack.sh <process>` (Java crash stack)
- `dexclass.sh` / `oatclass.sh`: disassemble LG framework code on the phone (LG jars fail dexdump verification, so use oatdump on the preopted oat)
- `svcwhy.sh` / `trystart.sh`: why an init service doesn't start (`Could not get process context` = SELinux domain missing)
- `labels.sh`: collect SELinux types used on disk (the source of `config/lg_undeclared_types.txt`)
