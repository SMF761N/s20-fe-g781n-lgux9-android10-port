#!/system/bin/sh
# on-device boot diagnostics for the S20FE/V60 port (run as adb root)
echo "== uptime: $(uptime)"
echo "== boot_completed=$(getprop sys.boot_completed) bootanim=$(getprop init.svc.bootanim) system_server=$(pidof system_server)"
echo "== vold.decrypt=$(getprop vold.decrypt) crypto.state=$(getprop ro.crypto.state) dev.bootcomplete=$(getprop dev.bootcomplete)"
echo "== crash buffer (java)"
logcat -d -b crash | grep -E "FATAL EXCEPTION|Process: |Caused by|^.*E AndroidRuntime: (java|android)" | tail -30
echo "== app crashes / ANR in main"
logcat -d | grep -E "AndroidRuntime|ANR in|Force finishing|has died|Boot is finished|Watchdog" | tail -30
echo "== top processes"
top -b -n 1 -m 12 | tail -14
echo "== services not running (restarting)"
getprop | grep -E "init.svc.*\[(restarting|stopped)\]" | head -40
