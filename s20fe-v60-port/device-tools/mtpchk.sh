#!/system/bin/sh
echo "usb config=$(getprop sys.usb.config) state=$(getprop sys.usb.state) persist=$(getprop persist.sys.usb.config) ffs.mtp=$(getprop sys.usb.mtp.device_type) ffs_ready=$(getprop sys.usb.ffs.ready)"
echo "== gadget"
ls -l /config/usb_gadget/g1/configs/b.1/ 2>/dev/null
cat /config/usb_gadget/g1/idVendor /config/usb_gadget/g1/idProduct /config/usb_gadget/g1/UDC 2>/dev/null
echo "== mtp device nodes"
ls -lZ /dev/mtp_usb /dev/usb_mtp_gadget /dev/usb-ffs/mtp 2>&1
echo "== MtpServer / UsbService logs"
logcat -d -b all | grep -iE "MtpServer|MtpService|MtpDatabase|mtp_usb|usb_mtp|UsbDeviceManager|MtpFfs|MtpDevHandle|IMtpHandle" | tail -25
echo "== processes"
ps -A | grep -iE "mtp|media.provider|externalstorage"
