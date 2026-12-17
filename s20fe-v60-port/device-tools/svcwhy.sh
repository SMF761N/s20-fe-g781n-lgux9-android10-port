#!/system/bin/sh
# svcwhy.sh <service-name> <binary> : why doesn't an init service run?
echo "state: $(getprop init.svc.$1)"
cat /product/etc/init/$1.rc 2>/dev/null
ls -lZ $2
logcat -d -b all | grep -E "$1" | grep -iE "init|avc|domain|setexeccon|exited|could not|failed" | tail -8
dmesg | grep -iE "$1" | tail -5
