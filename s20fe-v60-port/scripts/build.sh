#!/usr/bin/env bash
# Build the S20 FE (SM-G781N) <- LG V60 (Android 10) port from the stock firmware files.
#
#   scripts/build.sh --kdz V600TM10q_00_OPEN_CA_OP_0723.kdz \
#                    --atj5 SAMFW.COM_SM-G781N_KOO_G781NKSU1ATJ5_fac.zip \
#                    --gyj1 SAMFW.COM_SM-G781N_KOO_G781NKSSDGYJ1_fac.zip \
#                    [--work ~/s20build] [--out ./out] [--from STAGE]
#
# --atj5/--gyj1 take the SamFW zip or the AP_*.tar.md5 inside it.
# --kdz may be replaced by --v60-dir DIR holding system_a.img product_a.img vendor_a.img
# (the logical partitions of the V60 super, e.g. from an earlier extraction).
#
# Stages: extract selinux system product vendor boot pack   (--from restarts at a stage)
# Needs (Linux/WSL, no root): python3 (3.12+ for the zstd-free path), debugfs e2fsck resize2fs,
# simg2img img2simg, lz4, unzip, tar, readelf, gzip.
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
T="$REPO/tools"
. "$REPO/config/port.conf"
PY="python3 -I"

KDZ= V60DIR= ATJ5= GYJ1= WORK="$HOME/s20build" OUT="$REPO/out" FROM=extract
while [ $# -gt 0 ]; do
  case "$1" in
    --kdz) KDZ="$2"; shift 2 ;;  --v60-dir) V60DIR="$2"; shift 2 ;;
    --atj5) ATJ5="$2"; shift 2 ;;  --gyj1) GYJ1="$2"; shift 2 ;;
    --work) WORK="$2"; shift 2 ;; --out) OUT="$2"; shift 2 ;;  --from) FROM="$2"; shift 2 ;;
    *) echo "unknown arg $1"; exit 1 ;;
  esac
done
STAGES=(extract selinux system product vendor boot pack)
run_from=0; for i in "${!STAGES[@]}"; do [ "${STAGES[$i]}" = "$FROM" ] && run_from=$i; done
want() { for i in "${!STAGES[@]}"; do [ "${STAGES[$i]}" = "$1" ] && [ "$i" -ge "$run_from" ] && return 0; done; return 1; }

X="$WORK/extract"; S="$WORK/sepolicy"; I="$WORK/img"; G="$WORK/stage"
mkdir -p "$X" "$S" "$I" "$G" "$OUT"
log() { printf '\n\033[1m### %s\033[0m\n' "$*"; }
dget() { debugfs -R "dump \"$2\" \"$3\"" "$1" >/dev/null 2>&1; }       # dget img path-in-img local
dcat() { debugfs -R "cat \"$2\"" "$1" 2>/dev/null; }
put()  { $PY "$T/imgtool.py" "$@"; }                                     # put <img> put src dst [mode uid gid label]
grow() { e2fsck -fy "$1" >/dev/null 2>&1 || [ $? -le 1 ]; resize2fs "$1" "$2M" >/dev/null 2>&1; echo "$(basename "$1"): $2 MiB"; }
fsck_ok() { e2fsck -fn "$1" >/dev/null 2>&1 && echo "$(basename "$1"): fsck clean" || { echo "$(basename "$1"): FSCK ERRORS"; e2fsck -fn "$1" | tail -5; exit 1; }; }

# ---------------------------------------------------------------- extract
ap_tar() {  # zip-or-tar -> path of the AP tar (extracted into cwd when given a zip)
  case "$1" in
    *.zip) unzip -o -q -j "$1" 'AP_*' -d . && ls "$PWD"/AP_*.tar.md5 ;;
    *) echo "$1" ;;
  esac
}
stage_extract() {
  log "extract: Samsung ATJ5 (Android 10) - vendor, odm, boot ramdisk"
  if [ ! -f "$X/atj5/vendor.img" ]; then
    [ -n "$ATJ5" ] || { echo "--atj5 is required"; exit 1; }
    mkdir -p "$X/atj5" && cd "$X/atj5"
    tar -xf "$(ap_tar "$ATJ5")" boot.img.lz4 super.img.lz4
    lz4 -d -q -f boot.img.lz4 boot.img && lz4 -d -q -f super.img.lz4 super.sparse && rm -f *.lz4 ./AP_*.tar.md5
    simg2img super.sparse super.raw && rm super.sparse
    $PY "$T/lp.py" unpack super.raw lp >/dev/null && mv lp/vendor.img lp/odm.img . && rm -rf lp super.raw
    $PY "$T/bootimg.py" unpack boot.img boot >/dev/null
  fi
  log "extract: Samsung GYJ1 (Android 13) - kernel/dtb, dtbo, vbmeta"
  if [ ! -f "$X/gyj1/vbmeta.img" ]; then
    [ -n "$GYJ1" ] || { echo "--gyj1 is required"; exit 1; }
    mkdir -p "$X/gyj1" && cd "$X/gyj1"
    tar -xf "$(ap_tar "$GYJ1")" boot.img.lz4 dtbo.img.lz4 vbmeta.img.lz4
    for f in boot dtbo vbmeta; do lz4 -d -q -f $f.img.lz4 $f.img; done; rm -f *.lz4 ./AP_*.tar.md5
    $PY "$T/bootimg.py" unpack boot.img boot >/dev/null
  fi
  log "extract: LG V60 KDZ - system, product, vendor (for LG HALs)"
  if [ ! -f "$X/v60/system_a.img" ]; then
    mkdir -p "$X/v60" && cd "$X/v60"
    if [ -n "$V60DIR" ]; then
      for p in system_a product_a vendor_a; do cp --sparse=always "$V60DIR/$p.img" .; done
    else
      [ -n "$KDZ" ] || { echo "--kdz (or --v60-dir) is required"; exit 1; }
      $PY "$T/kdz.py" "$KDZ" extract . super
      $PY "$T/lp.py" unpack super.img lp >/dev/null && mv lp/system_a.img lp/product_a.img lp/vendor_a.img . && rm -rf lp super.img
    fi
  fi
  log "extract: file trees used by the HAL dependency resolver"
  cd "$X"
  if [ ! -d lgv/bin ]; then mkdir -p lgv; for d in bin lib lib64 etc overlay; do debugfs -R "rdump /$d lgv" v60/vendor_a.img >/dev/null 2>&1; done; fi
  if [ ! -d samv/bin ]; then mkdir -p samv; for d in bin lib lib64 etc; do debugfs -R "rdump /$d samv" atj5/vendor.img >/dev/null 2>&1; done; fi
  if [ ! -d lgsys/system/lib64 ]; then mkdir -p lgsys/system; for d in lib lib64 apex; do debugfs -R "rdump /system/$d lgsys/system" v60/system_a.img >/dev/null 2>&1; done; fi
  ls -la "$X/atj5" "$X/gyj1" "$X/v60" | grep -E "\.img$"
}

# ---------------------------------------------------------------- selinux
# LG plat policy + every domain permissive + types/domains that only LG's (absent) vendor policy defined
stage_selinux() {
  log "selinux: build plat_sepolicy.cil (also used as the debug-ramdisk userdebug policy)"
  cd "$S"; L="$X/v60"
  dget $L/system_a.img /system/etc/selinux/plat_sepolicy.cil lg_plat.cil
  dget $L/system_a.img /system/etc/selinux/mapping/29.0.cil lg_map.cil
  dget $L/product_a.img /etc/selinux/product_sepolicy.cil lg_product.cil
  dget $L/product_a.img /etc/selinux/mapping/29.0.cil lg_pmap.cil
  dget $X/atj5/vendor.img /etc/selinux/vendor_sepolicy.cil sam_vendor.cil
  dget $X/atj5/vendor.img /etc/selinux/plat_pub_versioned.cil sam_pub.cil
  for f in plat_property_contexts plat_file_contexts plat_service_contexts plat_hwservice_contexts; do dget $L/system_a.img /system/etc/selinux/$f lg_$f; done
  for f in product_property_contexts product_file_contexts product_service_contexts product_hwservice_contexts; do dget $L/product_a.img /etc/selinux/$f lg_$f; done
  rm -rf rc_sys rc_prod; mkdir -p rc_sys rc_prod
  debugfs -R "rdump /system/etc/init rc_sys" $L/system_a.img >/dev/null 2>&1
  for f in $(debugfs -R "ls /" $L/system_a.img 2>/dev/null | tr ' ' '\n' | grep '\.rc$'); do dget $L/system_a.img /$f rc_sys/root_$f; done
  debugfs -R "rdump /etc/init rc_prod" $L/product_a.img >/dev/null 2>&1

  $PY "$T/gensel.py" lg_plat.cil plat_debug.cil sam_vendor.cil lg_product.cil
  $PY "$T/missing_types.py" lg_missing.cil --cil lg_plat.cil lg_map.cil lg_product.cil lg_pmap.cil sam_vendor.cil sam_pub.cil \
    --ctx prop:lg_plat_property_contexts prop:lg_product_property_contexts file:lg_plat_file_contexts file:lg_product_file_contexts \
          service:lg_plat_service_contexts service:lg_product_service_contexts hwservice:lg_plat_hwservice_contexts hwservice:lg_product_hwservice_contexts
  cat lg_missing.cil >> plat_debug.cil
  $PY "$T/lgdomains.py" lg_domains.cil --cil plat_debug.cil lg_map.cil lg_product.cil lg_pmap.cil sam_vendor.cil sam_pub.cil \
    --fc lg_plat_file_contexts lg_product_file_contexts --rc rc_sys rc_prod --disk "$REPO/config/lg_undeclared_types.txt"
  cat plat_debug.cil lg_domains.cil > plat_final.cil
  echo "plat_final.cil: $(wc -c < plat_final.cil) bytes, $(grep -c '^(typepermissive' plat_final.cil) permissive domains"
  $PY "$T/selcheck.py" sam_vendor.cil,sam_pub.cil,lg_map.cil plat_final.cil lg_map.cil lg_product.cil lg_pmap.cil sam_pub.cil sam_vendor.cil | grep -E "^=="
}

# lge-res resources the LG framework reads: AOD brightness path (crashes on Samsung panels) and the grip filter
LGE_RES_PATCH="integer/config_aod_display_type=0 integer/config_grip_filter_version=0"
patch_apk_in_img() {  # img path-in-img
  local img="$1" p="$2" tmp="$G/$(basename "$2")"
  dget "$img" "$p" "$tmp.orig"
  $PY "$T/arscname.py" patch "$tmp.orig" "$tmp" $LGE_RES_PATCH
  put "$img" put "$tmp" "$p"
}

# ---------------------------------------------------------------- system
stage_system() {
  log "system: V60 system_a"
  local img="$I/system.img"
  cp --sparse=always "$X/v60/system_a.img" "$img"; grow "$img" $SYSTEM_SIZE_MB
  dcat "$img" /system/etc/prop.default > "$G/prop.default"
  sed -i -e 's/^ro.secure=.*/ro.secure=0/' -e 's/^ro.adb.secure=.*/ro.adb.secure=0/' -e 's/^ro.debuggable=.*/ro.debuggable=1/' \
         -e 's/^persist.sys.usb.config=.*/persist.sys.usb.config=mtp,adb/' "$G/prop.default"
  grep -q '^persist.sys.disable_rescue=' "$G/prop.default" || echo "persist.sys.disable_rescue=true" >> "$G/prop.default"
  put "$img" put "$G/prop.default" /system/etc/prop.default
  put "$img" put "$S/plat_final.cil" /system/etc/selinux/plat_sepolicy.cil
  # Samsung vendor fstab mount points that the LG root does not have
  for d in efs:efs_file prism:system_file optics:vendor_file spu:spu_file dqmdbg:dqmdbgblk_file \
           keydata:keydata_data_file keyrefuge:keyrefuge_data_file omr:system_file; do
    put "$img" mkdir "/${d%%:*}" 755 0 0 "u:object_r:${d##*:}:s0"
  done
  patch_apk_in_img "$img" /system/framework/lge-res/lge-res.apk
  fsck_ok "$img"
}

# ---------------------------------------------------------------- product
stage_product() {
  log "product: V60 product_a"
  local img="$I/product.img"
  cp --sparse=always "$X/v60/product_a.img" "$img"; grow "$img" $PRODUCT_SIZE_MB
  patch_apk_in_img "$img" /overlay/lge-res__auto_generated_rro_product.apk
  fsck_ok "$img"
}

# ---------------------------------------------------------------- vendor
stage_vendor() {
  log "vendor: Samsung ATJ5 vendor + LG HALs/props/glue"
  local img="$I/vendor.img" v="$G/vendor"; rm -rf "$v"; mkdir -p "$v"
  cp --sparse=always "$X/atj5/vendor.img" "$img"; grow "$img" $VENDOR_SIZE_MB

  # fstab: no AVB (images are modified), no FBE (LG vold + Samsung keymaster)
  dcat "$img" /etc/fstab.qcom > "$v/fstab.orig"; $PY "$T/fstab.py" "$v/fstab.orig" "$v/fstab.qcom"
  put "$img" put "$v/fstab.qcom" /etc/fstab.qcom
  # USB: the LG framework only knows AOSP function names
  dcat "$img" /default.prop | sed 's/^persist.sys.usb.config=.*/persist.sys.usb.config=mtp,adb/' > "$v/default.prop"
  put "$img" put "$v/default.prop" /default.prop
  # LG feature props
  dcat "$img" /build.prop > "$v/build.prop"
  for f in /build.prop /default.prop /odm/etc/build.prop; do dcat "$X/v60/vendor_a.img" $f; done > "$v/lg_all.prop"
  $PY "$T/lgprops.py" "$v/build.prop" "$v/lg.add" "$REPO/config/lg_prop_overrides.prop" "$v/lg_all.prop"
  cat "$v/lg.add" >> "$v/build.prop"; put "$img" put "$v/build.prop" /build.prop
  # LG OEM AIDs
  dcat "$img" /etc/group > "$v/group"; dcat "$img" /etc/passwd > "$v/passwd"
  grep -v '^#' "$REPO/config/lg_aids.txt" | while read -r n g; do
    [ -z "$n" ] && continue
    grep -q "^$n:" "$v/group"  || echo "$n::$g:" >> "$v/group"
    grep -q "^$n:" "$v/passwd" || echo "$n::$g:$g::/:/vendor/bin/sh" >> "$v/passwd"
  done
  put "$img" put "$v/group" /etc/group; put "$img" put "$v/passwd" /etc/passwd
  # seapp entries for LG OEM-uid apps
  dcat "$img" /etc/selinux/vendor_seapp_contexts > "$v/seapp"; cat "$REPO/config/vendor_seapp_contexts.append" >> "$v/seapp"
  put "$img" put "$v/seapp" /etc/selinux/vendor_seapp_contexts
  # Qualcomm listen (SVA) libs used by LGSystemServer from an app classloader -> vendor public libs
  dcat "$img" /etc/public.libraries.txt > "$v/public.libraries.txt"
  for l in liblistenjni.so liblistensoundmodel2.so; do grep -qx "$l" "$v/public.libraries.txt" || echo "$l" >> "$v/public.libraries.txt"; done
  put "$img" put "$v/public.libraries.txt" /etc/public.libraries.txt

  # LG HAL services + dependency closure
  $PY "$T/halclosure.py" "$X/lgv" "$X/samv" "$X/lgsys" "$v/hal" --exclude "$HAL_EXCLUDE"
  mkdir -p "$v/tree"
  { cat "$v/hal/files.txt"; printf '%s\n' lib/liblistenjni.so lib64/liblistenjni.so lib/liblistensoundmodel2.so lib64/liblistensoundmodel2.so; } |
    sort -u | while read -r f; do [ -n "$f" ] && mkdir -p "$v/tree/$(dirname "$f")" && cp -a "$X/lgv/$f" "$v/tree/$f"; done
  cat > "$v/spec.json" <<'EOF'
{"*": {"mode": "644", "uid": "0", "gid": "0", "label": "u:object_r:vendor_file:s0"},
 "bin/": {"mode": "755", "uid": "0", "gid": "2000", "label": "u:object_r:vendor_file:s0"}}
EOF
  put "$img" tree "$v/tree" / "$v/spec.json"
  put "$img" put "$v/hal/lge_hals.rc" /etc/init/lge_hals.rc 644 0 0 u:object_r:vendor_configs_file:s0
  put "$img" put "$v/hal/lge_hals.xml" /etc/vintf/manifest/lge_hals.xml 644 0 0 u:object_r:vendor_configs_file:s0
  # LG telephony component injection (LgeRIL) comes from an RRO
  put "$img" put "$X/lgv/overlay/TelephonyResCommon.apk" /overlay/TelephonyResCommon.apk 644 0 0 u:object_r:vendor_overlay_file:s0
  # our own glue
  put "$img" put "$REPO/overlay/vendor/etc/init/s20port.rc" /etc/init/s20port.rc 644 0 0 u:object_r:vendor_configs_file:s0
  put "$img" put "$REPO/overlay/vendor/bin/s20port_btaddr.sh" /bin/s20port_btaddr.sh 755 0 2000 u:object_r:vendor_file:s0
  put "$img" put "$REPO/overlay/vendor/usr/idc/sec_touchscreen.idc" /usr/idc/sec_touchscreen.idc 644 0 0 u:object_r:vendor_file:s0
  cp --sparse=always "$X/atj5/odm.img" "$I/odm.img"
  fsck_ok "$img"
}

# ---------------------------------------------------------------- boot
stage_boot() {
  log "boot: GYJ1 kernel/dtb (touch IC ZT7650M support) + ATJ5 first-stage ramdisk with debug ramdisk"
  local b="$G/boot"; rm -rf "$b"; cp -r "$X/gyj1/boot" "$b"
  $PY "$T/samimg.py" hexpatch "$b/kernel" $DEFEX_OLD $DEFEX_NEW
  local r="$G/ramdisk"; rm -rf "$r"; mkdir -p "$r"
  gzip -dc "$X/atj5/boot/ramdisk" > "$r/ramdisk.cpio"
  $PY "$T/cpio.py" cat "$r/ramdisk.cpio" fstab.qcom > "$r/fstab.orig"; $PY "$T/fstab.py" "$r/fstab.orig" "$r/fstab.qcom"
  $PY "$T/cpio.py" edit "$r/ramdisk.cpio" "$r/new.cpio" add:fstab.qcom:100640:"$r/fstab.qcom" add:force_debuggable:100644: \
     add:adb_debug.prop:100644:"$REPO/overlay/ramdisk/adb_debug.prop" add:userdebug_plat_sepolicy.cil:100644:"$S/plat_final.cil"
  gzip -9 -n -c "$r/new.cpio" > "$b/ramdisk"
  $PY "$T/bootimg.py" repack "$b" "$I/boot.img"
  $PY "$T/samimg.py" dtbo-strip "$X/gyj1/dtbo.img" "$I/dtbo.img"
  $PY "$T/samimg.py" vbmeta-disable "$X/gyj1/vbmeta.img" "$I/vbmeta.img"
}

# ---------------------------------------------------------------- pack
stage_pack() {
  log "pack: super + Odin AP tar"
  cd "$I"
  $PY "$T/lp.py" make super.raw $SUPER_SIZE $SUPER_METADATA $SUPER_GROUP:$SUPER_GROUP_MAX \
     system=system.img vendor=vendor.img product=product.img odm=odm.img
  img2simg super.raw super.img && rm super.raw
  lz4 -B6 --content-size -q -f super.img super.img.lz4 && rm super.img
  local name="AP_S20FE_V60port_$(date +%Y%m%d)"
  tar -H ustar -cf "$OUT/$name.tar" boot.img dtbo.img vbmeta.img super.img.lz4
  md5sum -t "$OUT/$name.tar" | sed "s|$OUT/||" >> "$OUT/$name.tar"; mv "$OUT/$name.tar" "$OUT/$name.tar.md5"
  rm -f super.img.lz4
  tar -tvf "$OUT/$name.tar.md5"; ls -l "$OUT/$name.tar.md5"
}

for st in "${STAGES[@]}"; do want "$st" && "stage_$st"; done
log "done"
