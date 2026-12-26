# Fixed event names only. Never print the source line, arguments, IDs or paths.
function hit(code) {
    if (!(code in seen)) {
        seen[code]=1
        print code
        fflush()
    }
}
{
    t=tolower($0)
    if (origin=="log" && t ~ /p1mc.*begin/) {hit("probe_marker");next}
    if (origin=="log" && t ~ /p1mc.*returned/) {hit("marker_end");next}
    if (origin=="log" && t ~ /logcat:.*(failed|error|denied|unable|cannot)|logd.*(failed to start|cannot start|start listener failed)/) hit("logd_fault")
    if (origin!="console" && t !~ /teemcdaemon|mcdaemon|mcdriverdaemon|mobicore|trustonic|mc_admin|mcregistry|mcdrvmodule|tee_mc|daemond|p1-mc-start/) next
    if (t ~ /mc_admin_wait_for_daemon|daemon not connected after/) {hit("admin_wait");next}
    if (t ~ /mobicore_init:|mobicore_probe:|probe of mobicore|mcdrvmoduleapi/) next
    hit("any_mc")
    err=(t ~ /fail|error|unable|cannot|couldn.t|denied|missing|invalid|fatal|not found|read.only|warning|errno|aborted|not permitted|not ready|no such/)
    if (t ~ /cannot link executable|execv.*failed|cannot execute|exec format error|inaccessible or not found|cannot locate symbol|linker.*not found/) hit("exec")
    if (t ~ /cannot locate symbol|undefined symbol/) hit("missing_symbol")
    if (t ~ /permission denied|access denied|operation not permitted|eacces|eperm/) hit("denied")
    if (t ~ /avc:.*denied/) {
        hit("selinux")
        if (t ~ /permissive=1/) hit("permissive")
        if (t ~ /permissive=0/) hit("enforcing")
    }
    if (t ~ /read.only file ?system|erofs: read.only|errno[ =:]+30([^0-9]|$)/) hit("rofs")
    if (t ~ /no such file|enoent/) hit("missing")
    if (t ~ /no such device|enodev|device not available/) hit("nodevice")
    if (t ~ /resource busy|ebusy|address already in use/) hit("busy")
    if (t ~ /invalid argument|einval/) hit("invalid")
    if (t ~ /timed out|etimedout/) hit("timeout")
    if (t ~ /no space left|enospc/) hit("no_space")
    if (t ~ /input.output error|i\/o error/) hit("io")
    if (t ~ /open failed|error opening|failed to open|cannot open|could not open|unable to open/) hit("open")
    if (t ~ /version/ && t ~ /error|mismatch|fail|not supported|incompatible|unsupported/) hit("version")
    if (t ~ /admin interface not .*ready|admin interface not ready/) hit("admin")
    if (t ~ /driver closed|device is closed/) hit("devclosed")
    if (t ~ /registry to appear|registry.*not found|registry.*not available|registry.*unavailable/) hit("registry")
    if (err && t ~ /file ?system|partition|storage|fsd2/) hit("storage")
    if (t ~ /driver .*missing, ignore/) hit("skip")
    else if (t ~ /driver.*(couldn.t be loaded|load failed|retrying)|failed to load.*driver|error loading.*driver/) hit("load_error")
    if (t ~ /driver .*already loaded|enqueued for loading|driver .*loaded successfully/) hit("loaded")
    if (t ~ /tee is ready/) hit("tee_ready")
    if (t ~ /tee halted|tee.*panic|failed to get tee version|secure world.*fail/) hit("tee_fault")
    if (t ~ /daemon running/) hit("daemon_running")
    if (t ~ /daemon stopping|daemon exiting/) hit("daemon_stop")
    if (t ~ /daemon forked/) hit("fork")
    if (t ~ /unrecognized option|invalid option|unknown option|usage: .*mcdriver|bad argument/) hit("usage")
    if (err && t ~ /socket|connection|bind failed/) hit("socket")
    if (err && t ~ /setprop|set property|property_set|trustonic.ready|set.*property/) hit("prop")
    if (t ~ /fatal signal|aborting|sigabrt|sigsegv|sigill|segmentation fault|killed by signal/) hit("crash")
    if (err && t ~ /\/dev\/mobicore/) hit("devpath")
    if (err && t ~ /persist|mcregistry/) hit("regpath")
    if (err && t ~ /t-base-tui|trusted ui|tui starter/) hit("tui")
    if (err && t !~ /driver .*missing, ignore/) hit("fallback_error")
}
