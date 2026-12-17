#!/vendor/bin/sh
# Samsung keeps the factory Bluetooth MAC in efs; the LG BT stack falls back to this property.
a=$(cat /mnt/vendor/efs/bluetooth/bt_addr 2>/dev/null)
[ -n "$a" ] && setprop persist.service.bdroid.bdaddr "$a"
