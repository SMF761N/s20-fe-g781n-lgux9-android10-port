# device-tools

Diagnostic scripts to run on the phone over adb root. Usage:
```sh
adb push device-tools/status.sh /data/local/tmp/
adb shell sh /data/local/tmp/status.sh
```
(On Windows PowerShell, quotes and `|` inside `adb shell '...'` easily get mangled, so pushing a script and running it is safer.)

| Script | Purpose |
|---|---|
| `status.sh` | boot_completed, USB state, crash counts per process, LG HAL running state |
| `diag.sh` | crash buffer, ANR, top, stopped/restarting services |
| `allcrash.sh` / `ssdeath2.sh` / `watchss.sh` | Every crash in this boot, system_server death cause, catch the moment system_server/SystemUI restarts |
| `jstack.sh <process>` | Last Java crash stack for that process |
| `dexclass.sh <apk/jar> <class>` / `oatclass.sh <oat> <Class> <method> <out>` | Disassemble framework code on the phone |
| `svcwhy.sh <svc> <bin>` / `trystart.sh <svc>` | Why an init service doesn't start |
| `labels.sh` | Collect SELinux types used on disk (to find undeclared types) |
| `tsp.sh` / `touchcap.sh` | Touch IC status, raw touch event capture |
| `btcheck.sh` / `mtpchk.sh` / `screencycle.sh` | Bluetooth, MTP, screen off/on stability checks |
| `md5parts.sh` | md5 of each logical partition (to compare against a build) |
