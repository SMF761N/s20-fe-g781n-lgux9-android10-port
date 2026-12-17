#!/system/bin/sh
# when/why did system_server die (this boot), using logs + dropbox + anr
echo "uptime: $(uptime)  system_server pid=$(pidof system_server)  start=$(ps -o STIME= -p $(pidof system_server))"
echo "== zygote/init view"
logcat -d -b all | grep -E "system_server.*(died|exited|Exit)|Process system_server|Zygote.*Process [0-9]+ exited|WATCHDOG KILLING|Watchdog: \*\*\*|FATAL EXCEPTION IN SYSTEM PROCESS|>>> system_server <<<|sysui_|Kernel panic" | tail -15
echo "== system_server fatal (java)"
logcat -d -b crash | grep -A20 "FATAL EXCEPTION IN SYSTEM PROCESS" | sed -E 's/.*AndroidRuntime: //' | head -25
echo "== system_server native"
logcat -d -b crash | grep -A16 ">>> system_server <<<" | grep -E "Abort|signal|#0[0-6]" | sed -E 's/.*F DEBUG   : //' | head -10
echo "== anr / watchdog traces"
ls -lt /data/anr | head -5
echo "== dropbox"
dumpsys dropbox 2>/dev/null | grep -E "system_server_(crash|watchdog|native_crash|anr)|SYSTEM_RESTART|system_server_wtf" | tail -8
