#!/system/bin/sh
# Recovery init invokes these stages only on the storage request. They
# inspect mount metadata, never the contents of the authentication record.
pv=/mnt/.p1-gk
pub=/mnt/vendor/persist
rec=mcRegistry/failure_records.dat
block=/dev/block/by-name/persist
p1state() {
    /system/bin/setprop twrp.p1.view "$1" || exit 1
}
p1fail() {
    /system/bin/setprop twrp.p1.fault "$1"
    p1state blocked
    exit 1
}
p1dev() {
    [ -b "$block" ] || return 1
    bp=$(/system/bin/readlink -f "$block") || return 1
    case "$bp" in /dev/block/*) ;; *) return 1 ;; esac
    leaf=${bp##*/}
    case "$leaf" in ''|*[!a-zA-Z0-9_-]*) return 1 ;; esac
    sys=/sys/class/block/$leaf
    /system/bin/grep -qx PARTNAME=persist "$sys/uevent" || return 1
    /system/bin/grep -qx DEVTYPE=partition "$sys/uevent" || return 1
    IFS= read -r mm < "$sys/dev" || return 1
    printf '%s\n' "$mm" | /system/bin/grep -qE '^[0-9]+:[0-9]+$'
}
p1dirs() {
    for dir in /mnt /mnt/vendor "$pub" "$pv" "$pv/full" "$pv/view"; do
        [ -d "$dir" ] && [ ! -L "$dir" ] || return 1
    done
    [ "$(/system/bin/stat -c %u:%a "$pv")" = 0:700 ]
}
p1record() {
    [ -d "$1/mcRegistry" ] && [ ! -L "$1/mcRegistry" ] || return 1
    f=$1/$rec
    [ -f "$f" ] && [ ! -L "$f" ] && [ -s "$f" ] || return 1
    # Refuse hard links, a non-system owner, special modes and world write.
    # Never create, replace, reset, relabel or change permissions on it.
    perm=$(/system/bin/stat -c %h:%u:%g:%a "$f") || return 1
    case "$perm" in
        1:1000:*:600|1:1000:*:640|1:1000:*:644|1:1000:1000:660|1:1000:1000:664) return 0 ;;
    esac
    return 1
}
p1layout() {
    /system/bin/awk -v dev="$mm" -v mode="$1" -v pv="$pv" -v pub="$pub" -v rec="$rec" '
    function matchentry(root,where,rw,   f,j) {
        f="," $6 ","
        if ($4!=root || $5!=where || !index(f,"," rw ",") ||
            !index(f,",nosuid,") || !index(f,",nodev,") || !index(f,",noexec,")) return 0
        for (j=7; j<=NF && $j!="-"; j++) {}
        return ($(j+1)=="ext4" && index("," $(j+3) ",",",rw,") && !index("," $(j+3) ",",",noload,"))
    }
    {
        localpath=($5==pv || $5==pub || index($5,pv "/")==1 || index($5,pub "/")==1)
        if ($3!=dev) { if (localpath) bad=1; next }
        count++
        if (mode=="private" && matchentry("/",pv "/full","rw")) full++
        else if (mode=="private" && matchentry("/",pv "/view","ro")) ro++
        else if ((mode=="active" || mode=="closed") && matchentry("/",pub,"ro")) ro++
        else if (mode=="active" && matchentry("/" rec,pub "/" rec,"rw")) one++
        else bad=1
    }
    END {
        if (bad) exit 1
        if (mode=="unused" && count==0) exit 0
        if (mode=="private" && count==2 && full==1 && ro==1) exit 0
        if (mode=="active" && count==2 && ro==1 && one==1) exit 0
        if (mode=="closed" && count==1 && ro==1) exit 0
        exit 1
    }' /proc/self/mountinfo
}
p1firmware() {
    [ "$(/system/bin/getprop ro.product.device)" = RE5C86L1 ] &&
    [ "$(/system/bin/getprop ro.boot.hardware)" = mt6877 ] &&
    [ "$(/system/bin/getprop ro.boot.slot_suffix)" = _a ] &&
    [ "$(/system/bin/getprop ro.boot.vbmeta.digest)" = 17488c7d8e736f9c361e80ca2bff2f0f7ed216d5906522122a24e36beb4d9e55 ] &&
    [ "$(/system/bin/getprop ro.twrp.fastbootd)" = 0 ] &&
    [ "$(/system/bin/getprop ro.build.version.release)" = 15 ] &&
    [ "$(/system/bin/getprop ro.build.version.security_patch)" = 2025-10-01 ] &&
    [ "$(/system/bin/getprop ro.vendor.build.security_patch)" = 2025-10-01 ] &&
    [ "$(/system/bin/getprop ro.board.api_level)" = 30 ] &&
    [ "$(/system/bin/getprop twrp.p1.request)" = 1 ]
}
case "$1" in
    --p1-view|--p1-audit|--p1-closed|--p1-guard|--p1-stage)
        p1firmware || p1fail firmware
        p1dev || p1fail partition
        p1dirs || p1fail directories
        vstate=$(/system/bin/getprop twrp.p1.view) || p1fail property
        case "$1" in
            --p1-stage)
                [ -z "$vstate" ] && p1layout unused || p1fail busy
                # The original slot and update guard must also pass before mounting.
                ;;
            --p1-view)
                [ "$vstate" = mounting ] && p1layout private || p1fail views
                p1record "$pv/full" && p1record "$pv/view" || p1fail record
                p1state publish
                exit 0 ;;
            --p1-audit)
                [ "$vstate" = publish ] && p1layout active || p1fail exposure
                p1record "$pub" || p1fail record
                p1state active
                exit 0 ;;
            --p1-closed)
                p1layout closed || p1fail close
                p1state closed
                exit 0 ;;
            --p1-guard)
                [ "$vstate" = active ] && p1layout active && p1record "$pub" || p1fail recheck
                ;;
        esac ;;
    --P1)
        # Same UID and group as the stock Gatekeeper service. Test access
        # without opening the file or performing a trial write.
        [ "$(/system/bin/getprop twrp.p1.view)" = active ] &&
            [ -r "$pub/$rec" ] && [ -w "$pub/$rec" ] || exit 17 ;;
    *) exit 1 ;;
esac
if [ "$1" = "--p1-guard" ] || [ "$1" = "--p1-stage" ]; then
    p1stop() {
        /system/bin/setprop twrp.p1.guard "$1"
        exit 1
    }
    /system/bin/setprop twrp.p1.guard checking || exit 1
    [ "$(/system/bin/getprop ro.boot.slot_suffix)" = "_a" ] || p1stop slot
    [ "$(/system/bin/getprop ro.twrp.fastbootd)" = 0 ] || p1stop mode
    [ "$(/system/bin/getprop twrp.p1.request)" = 1 ] || p1stop request
    /system/bin/grep -q ' /metadata ext4 ' /proc/mounts || p1stop metadata
    [ -d /metadata/vold/metadata_encryption/key ] || p1stop volume
    [ -x /metadata/vold ] && [ -r /metadata/vold ] || p1stop metadata
    cpfile=/metadata/vold/checkpoint
    if [ -e "$cpfile" ] || [ -L "$cpfile" ]; then
        [ -f "$cpfile" ] && [ ! -L "$cpfile" ] || p1stop checkpoint
        printf 0 | /system/bin/cmp -s - "$cpfile" || p1stop checkpoint
    fi
    if [ -e /metadata/ota ] || [ -L /metadata/ota ]; then
        [ -d /metadata/ota ] && [ ! -L /metadata/ota ] && [ -r /metadata/ota ] && [ -x /metadata/ota ] || p1stop ota
        if [ -e /metadata/ota/state ] || [ -L /metadata/ota/state ]; then
            [ -f /metadata/ota/state ] && [ ! -L /metadata/ota/state ] &&
                [ -r /metadata/ota/state ] && [ ! -s /metadata/ota/state ] || p1stop ota
        fi
        if [ -e /metadata/ota/snapshots ] || [ -L /metadata/ota/snapshots ]; then
            [ -d /metadata/ota/snapshots ] && [ ! -L /metadata/ota/snapshots ] &&
                [ -r /metadata/ota/snapshots ] && [ -x /metadata/ota/snapshots ] || p1stop ota
            for snap in /metadata/ota/snapshots/*; do
                if [ -e "$snap" ] || [ -L "$snap" ]; then p1stop ota; fi
            done
        fi
    fi
    # AOSP bootloader_message_ab.slot_suffix is at offset 2048.
    # Accept only the standard 32-byte two-slot BCAB version 1 record.
    [ -b /dev/block/by-name/misc ] || p1stop misc
    p1bytes=$(/system/bin/od -A n -v -t u1 -j 2048 -N 32 /dev/block/by-name/misc 2>/dev/null) || p1stop misc
    printf '%s\n' "$p1bytes" | /system/bin/awk '
        function bxor(x,y,    z,bit) {
            z=0
            for (bit=1; x>0 || y>0; bit*=2) {
                if (x%2 != y%2) z+=bit
                x=int(x/2)
                y=int(y/2)
            }
            return z
        }
        { for (i=1; i<=NF; i++) {
            if ($i !~ /^[0-9]+$/ || $i+0>255) bad=1
            octet[n+0]=$i+0
            n++
        } }
        END {
            if (bad || n!=32) exit 11
            if (octet[4]!=66 || octet[5]!=67 || octet[6]!=65 || octet[7]!=66 ||
                octet[8]!=1 || octet[9]%8!=2) exit 12
            crc=4294967295
            for (i=0; i<28; i++) {
                crc=bxor(crc,octet[i])
                for (j=0; j<8; j++) {
                    if (crc%2) crc=bxor(int(crc/2),3988292384)
                    else crc=int(crc/2)
                }
            }
            expected=octet[28]+256*octet[29]+65536*octet[30]+16777216*octet[31]
            if (4294967295-crc!=expected) exit 13
            # The kernel supplies the slot. Reject a conflicting suffix.
            if (!((octet[0]==95 && octet[1]==97 && octet[2]==0) ||
                  (octet[0]==0 && octet[1]==0 && octet[2]==0 && octet[3]==0))) exit 14
            # Priority, remaining attempts, successful boot, no verity corruption.
            if (octet[12]%16==0 || int(octet[12]/16)%8==0 ||
                octet[12]<128 || octet[13]%2!=0) exit 15
        }'
    p1result=$?
    unset p1bytes
    case "$p1result" in
        0) ;;
        11|12) p1stop layout ;;
        13) p1stop checksum ;;
        14) p1stop slot ;;
        15) p1stop unconfirmed ;;
        *) p1stop read_error ;;
    esac
    if [ "$1" = "--p1-stage" ]; then
        p1state mounting
        exit 0
    fi
    /system/bin/setprop twrp.p1.guard passed || exit 1
    exec /system/bin/recovery --p1-check-services
    exit 1
fi

# Recovery only. Run with the same system UID as the normal MobiCore service.
# Check the temporary XML views before continuing the Test 7 startup sequence.
# Only a short status number is saved in the private in-memory directory.
p1verify() {
    /system/bin/cmp -s /system/etc/p1-vintf/vendor/manifest.xml /vendor/etc/vintf/manifest.xml || return 11
    for item in android.hardware.boot@1.1.xml android.hardware.boot@1.2.xml android.hardware.health@2.1.xml
    do
        /system/bin/cmp -s "/system/etc/p1-vintf/vendor/manifest/$item" "/vendor/etc/vintf/manifest/$item" || return 12
    done
    if [ -d /odm/etc/vintf ]; then
        /system/bin/cmp -s /system/etc/p1-vintf/odm/manifest.xml /odm/etc/vintf/manifest.xml || return 13
    else
        for item in /odm/etc/manifest.xml /odm/etc/manifest_*.xml; do
            if [ -e "$item" ]; then return 14; fi
        done
    fi
    return 0
}
p1verify
state=$?
(umask 077; echo "$state" > /tmp/p1mc/vintf)
if [ "$state" != 0 ]; then exit "$state"; fi
exec /system/bin/sh /system/bin/p1-mc-start.sh "$@"
