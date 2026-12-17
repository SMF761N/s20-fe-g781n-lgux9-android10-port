#!/system/bin/sh
# turn the screen off/on N times and check system_server survives
N=${1:-4}
P0=$(pidof system_server); echo "system_server: $P0  boot=$(getprop sys.boot_completed)"
echo "overlay com.lge state:"; cmd overlay list com.lge 2>/dev/null | head -3
before=$(dumpsys dropbox 2>/dev/null | grep -c system_server_crash)
i=1
while [ $i -le $N ]; do
  input keyevent 26; sleep 6; input keyevent 26; sleep 4
  echo "cycle $i: system_server=$(pidof system_server)"; i=$((i+1))
done
after=$(dumpsys dropbox 2>/dev/null | grep -c system_server_crash)
echo "system_server_crash entries: before=$before after=$after"
logcat -d | grep -E "DisplayPowerControllerEx.*aod|TouchFilterInputStageHelper" | tail -3
