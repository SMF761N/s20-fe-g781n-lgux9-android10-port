#!/system/bin/sh
# watch system_server / systemui pids for N seconds, dump the crash when one changes
N=${1:-40}; S0=$(pidof system_server); U0=$(pidof com.android.systemui)
echo "start: ss=$S0 sysui=$U0"
i=0
while [ $i -lt $N ]; do
  S=$(pidof system_server); U=$(pidof com.android.systemui)
  if [ "$S" != "$S0" ] || [ "$U" != "$U0" ]; then echo "[$i s] CHANGED ss=$S sysui=$U"; break; fi
  sleep 1; i=$((i+1))
done
sleep 3
logcat -d -b crash > /data/local/tmp/cr.txt
L=$(grep -n -E "FATAL EXCEPTION|>>> (system_server|com.android.systemui) <<<" /data/local/tmp/cr.txt | tail -1 | cut -d: -f1)
[ -n "$L" ] && sed -n "${L},$((L+26))p" /data/local/tmp/cr.txt | sed -E 's/.*(AndroidRuntime|DEBUG   ): //'
logcat -d | grep -E "WATCHDOG KILLING|GOODBYE|GlobalActions" | tail -6
