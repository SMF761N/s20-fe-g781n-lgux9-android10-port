#!/system/bin/sh
# oatclass.sh <oat-file> <ClassSimpleName> <method-filter> <out> : dump dex code of a class from a preopted boot oat
cd /data/local/tmp
oatdump --oat-file=$1 --class-filter=$2 --method-filter=$3 --no-disassemble 2>/dev/null > $4
wc -l $4
