#!/system/bin/sh
# One run of the original Android daemon. No key, PIN, or user-data actions.
# Each status file is private to UID system on recovery's temporary filesystem.
oldmask=$(umask)
umask 077
dir=/tmp/p1mc
{
    echo "started 1"
    read uptime rest < /proc/uptime
    echo "begin ${uptime%%.*}"
    n=0; found=0; readable=0
    for f in "$@"; do
        case "$f" in
            /vendor/app/mcRegistry/*.drbin|/odm/vendor/app/mcRegistry/*.drbin)
                n=$((n+1))
                if [ -f "$f" ]; then
                    found=$((found+1))
                    if [ -r "$f" ]; then readable=$((readable+1)); fi
                fi ;;
        esac
    done
    echo "listed $n"
    echo "found $found"
    echo "readable $readable"
    if [ -r /dev/mobicore ] && [ -w /dev/mobicore ]; then echo "admin 1"; else echo "admin 0"; fi
    if [ -r /dev/mobicore-user ] && [ -w /dev/mobicore-user ]; then echo "client 1"; else echo "client 0"; fi
    if [ -x /mnt/vendor/persist/mcRegistry ]; then echo "registry 1"; else echo "registry 0"; fi
    if [ -S /dev/socket/logdw ]; then echo "writer 1"; else echo "writer 0"; fi
} > "$dir/begin"
# Restrict the log marker to this process. Save only the numeric result.
/system/bin/log -p i -t P1MC begin 2>/dev/null
echo "logcall $?" > "$dir/logcall"
# The status is captured inside the left side of the pipeline. No raw
# console output is written to storage. A missing scratch directory
# must not prevent the original executable from being launched.
{
    umask "$oldmask"
    /system/bin/mcDriverDaemon "$@"
    rc=$?
    umask 077
    read uptime rest < /proc/uptime
    {
        echo "exit $rc"
        echo "end ${uptime%%.*}"
        /system/bin/log -p i -t P1MC returned >/dev/null 2>&1
    } > "$dir/end"
} 2>&1 | /system/bin/awk -v origin=console -f /system/etc/p1-mc-events.awk > "$dir/console"
if read key status < "$dir/end" && [ "$key" = exit ]; then
    case "$status" in ''|*[!0-9]*) exit 125 ;; *) exit "$status" ;; esac
fi
exit 125
