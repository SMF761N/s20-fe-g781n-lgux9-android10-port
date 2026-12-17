#!/system/bin/sh
echo "ftmitem hal: $(getprop init.svc.vendor.lge-ftmitem-hal-1-0)  btaddr svc: $(getprop init.svc.s20port-btaddr)  prop: $(getprop persist.service.bdroid.bdaddr)"
svc bluetooth enable; sleep 10
echo "bt crashes: $(logcat -d -b crash | grep -c '>>> com.android.bluetooth')"
dumpsys bluetooth_manager | grep -E "enabled:|state:|address:|name:" | head -6
logcat -d | grep -iE "bt_btif|bluetooth_load_bdaddress|Failed to fetch local bdaddr|ftm item|BluetoothAdapterService.*(state|enable)" | tail -8
