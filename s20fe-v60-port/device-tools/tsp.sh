#!/system/bin/sh
T=/sys/class/sec/tsp
ls $T 2>&1 | head -30
for c in get_fw_ver_ic get_chip_vendor get_x_num get_y_num; do
  echo $c > $T/cmd 2>/dev/null; sleep 0.2
  echo "$c -> $(cat $T/cmd_status 2>/dev/null) : $(cat $T/cmd_result 2>/dev/null)"
done
echo "== tsp related state"
for f in enabled input/enabled prox_power_off virtual_prox support_feature; do [ -e $T/$f ] && echo "$f=$(cat $T/$f)"; done
echo "== irq"
cat /proc/interrupts | grep -iE "tsp|sec_|touch|stm|syna|goodix" | head
echo "== dmesg tsp"
dmesg | grep -iE "\[sec_input\]|tsp|sec_ts|stm_ts" | tail -15
echo "== UnsatisfiedLink"
logcat -d -b crash | grep -m2 -E "UnsatisfiedLinkError"
