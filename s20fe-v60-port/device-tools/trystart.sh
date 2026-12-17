#!/system/bin/sh
# trystart.sh <service> : ask init to start a service and show init's answer
setprop ctl.start $1
sleep 1
dmesg | grep -E "ctl.start|$1" | grep -v interface_start | tail -n 5
echo "state=$(getprop init.svc.$1)"
