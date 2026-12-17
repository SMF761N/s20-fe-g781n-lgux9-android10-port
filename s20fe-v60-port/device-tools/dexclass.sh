#!/system/bin/sh
# dexclass.sh <apk/jar> <com.x.Class> <out>  -- disassemble one class with on-device dexdump
F=$1; C="L$(echo $2 | tr . /);"; O=$3
cd /data/local/tmp    # dexdump extracts classes*.dex into cwd
dexdump -d "$F" 2>/dev/null | awk -v c="$C" '
  /^Class #/ {on=0}
  index($0, "Class descriptor  : '"'"'" c "'"'"'") {on=1}
  on {print}' > "$O"
wc -l "$O"
