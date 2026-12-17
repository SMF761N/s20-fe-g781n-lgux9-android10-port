#!/system/bin/sh
echo "== uptime: $(uptime)"
echo "boot_completed=$(getprop sys.boot_completed) usb=$(getprop sys.usb.state)"
echo "== crashes per process (this boot)"
logcat -d -b crash | grep "Process: " | sed -E 's/.*Process: ([^,]+),.*/\1/' | sort | uniq -c | sort -rn | head
echo "== last LGSystemServer cause"
P=$(logcat -d -b crash | grep "Process: com.lge.systemserver, PID" | tail -1 | sed -E 's/.*PID: ([0-9]+).*/\1/')
[ -n "$P" ] && logcat -d -b crash | grep -E " $P +$P E AndroidRuntime" | grep -A6 "Caused by" | sed -E 's/.*AndroidRuntime: //' | head -8
echo "== focus"
dumpsys window | grep -E "mCurrentFocus|mFocusedApp" | head -2
echo "== LG HALs running"
getprop | grep -E "init.svc.vendor.lge|init.svc.lge" | grep -c running
getprop | grep -E "init.svc.(vendor.)?lge" | grep -v running | head -10
