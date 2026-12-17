#!/system/bin/sh
sync
for p in system vendor product odm; do set -- $(md5sum /dev/block/mapper/$p); echo "$p $1"; done
set -- $(head -c 56111120 /dev/block/by-name/boot | md5sum); echo "boot $1"
set -- $(head -c 2862382 /dev/block/by-name/dtbo | md5sum); echo "dtbo $1"
