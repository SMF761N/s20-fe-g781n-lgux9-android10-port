#!/system/bin/sh
# capture raw touch events for N seconds (default 15)
N=${1:-15}
timeout $N getevent -lt /dev/input/event3 > /data/local/tmp/touch_raw.txt 2>&1
echo "raw lines: $(wc -l < /data/local/tmp/touch_raw.txt)"
head -12 /data/local/tmp/touch_raw.txt
echo "== mapper after capture"
dumpsys input | grep -A3 "sec_touchscreen" | head -4
dumpsys input | grep -E "Last Raw Touch|Last Cooked Touch" | head -2
echo "== dmesg zinitix during capture"
dmesg | grep -iE "zt_ts|sec_input" | grep -viE "cmd|show" | tail -8
