#!/system/bin/sh
# dump every distinct SELinux type used by files on system/product/vendor/odm
for d in / /system /product /vendor /odm; do
  ls -RZ $d 2>/dev/null
done | grep -oE "u:object_r:[A-Za-z0-9_]+:s0" | sort -u | sed -E 's/u:object_r:(.*):s0/\1/' > /data/local/tmp/types_on_disk.txt
wc -l /data/local/tmp/types_on_disk.txt
