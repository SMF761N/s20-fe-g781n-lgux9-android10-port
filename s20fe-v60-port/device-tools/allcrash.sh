#!/system/bin/sh
logcat -d -b crash > /data/local/tmp/cr.txt
echo "lines: $(wc -l < /data/local/tmp/cr.txt)  ss=$(pidof system_server) sysui=$(pidof com.android.systemui)"
grep -E "Process: |>>> .* <<<|FATAL EXCEPTION" /data/local/tmp/cr.txt | sed -E 's/^.{19}//' | sort | uniq -c | sort -rn | head
L=$(grep -n "FATAL EXCEPTION" /data/local/tmp/cr.txt | tail -1 | cut -d: -f1)
[ -n "$L" ] && sed -n "${L},$((L+22))p" /data/local/tmp/cr.txt | sed -E 's/.*AndroidRuntime: //'
echo "== zygote deaths"
logcat -d | grep -E "Zygote  : Process [0-9]+ exited due to signal" | tail -5
logcat -d | grep -E "Process com.android.systemui .* has died|system_server.*died" | tail -3
