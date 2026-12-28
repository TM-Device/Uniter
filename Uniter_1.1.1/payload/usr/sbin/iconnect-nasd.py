#!/usr/bin/python3

import os
import re
import json
import time
import subprocess
import hashlib
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, "/usr/libexec")
import uniter_status

from collections import deque

ROOT = "/tmp/iconnect-nas"
REG = "/etc/iconnect-nas/disks.json"
CONF = ROOT + "/shares.conf"
EVENTS = ROOT + "/events"
MOUNTS = ROOT + "/mnt"
SYS = "/sys/class/block"
STATE = ROOT + "/state.json"
PUBLIC_STATE = ROOT + "/public-status.json"
COMMANDS = ROOT + "/web-commands"
GENERATION = os.urandom(16).hex()
history = deque(maxlen=80)
results = deque(maxlen=24)
attached_at = {}
last_state = 0
last_topology = {}
os.makedirs(COMMANDS, mode=0o700, exist_ok=True)
os.chmod(COMMANDS, 0o700)
# Commands from a previous daemon lifetime must never be replayed.
for filename in os.listdir(COMMANDS):
    if re.fullmatch(r"[a-f0-9]{32}\.json", filename):
        os.unlink(COMMANDS + "/" + filename)

os.makedirs(EVENTS, exist_ok=True)
os.makedirs(MOUNTS, exist_ok=True)

def log(text):
    print(text, flush=True)
    history.append({"time": int(time.time()), "text": text[:420]})

def run(*args):
    return subprocess.run(
        args, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True
    )

def read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return ""

def write(path, value):
    with open(path, "w") as f:
        f.write(str(value))

def atomic(path, text, private=False):
    tmp = path + ".new"
    with open(tmp, "w") as f:
        if private:os.fchmod(f.fileno(),0o600)
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)

with open(REG) as f:
    registry = json.load(f)

uid = run("id", "-u", "nasuser").stdout.strip()
gid = run("id", "-g", "nasuser").stdout.strip()

supported = {
    "ntfs": "ntfs3",
    "ntfs3": "ntfs3",
    "vfat": "vfat",
    "exfat": "exfat",
    "ext4": "ext4",
    "ext3": "ext4",
    "ext2": "ext4"
}

active = {}
pending = set()
ejected = set()
blocked = set()
retry = {}
attempts = {}
mount_issues = {}
last_status_error = 0
ledstates = {}
selected = None
selected_at = 0
applied = None
counter = 0
last_rename_check = 0

def led(port, mode):
    if ledstates.get(port) == mode:
        return

    base = "/sys/class/leds/usb%d:blue" % port

    write(base + "/trigger", "none")

    if mode in ("slow", "fast"):
        write(base + "/trigger", "timer")
        delay = 600 if mode == "slow" else 150
        write(base + "/delay_on", delay)
        write(base + "/delay_off", delay)
    else:
        write(base + "/brightness",
              read(base + "/max_brightness") if mode == "on" else "0")

    ledstates[port] = mode

def topology():
    result = {}
    names = os.listdir(SYS)

    for name in sorted(names):
        if not re.fullmatch(r"sd[a-z]+", name):
            continue

        path = os.path.realpath(SYS + "/" + name)
        match = re.search(r"/1-1\.([1-4])(?:[./:]|$)", path)

        if not match:
            continue

        port = int(match.group(1))
        sequence = read(SYS + "/" + name + "/diskseq")
        key = (name, sequence, path)

        parts = [
            n for n in names
            if re.fullmatch(re.escape(name) + r"\d+", n)
        ]

        result[key] = (port, sorted(parts) or [name])

    return result

def blockinfo():
    result = {}

    for line in run("block", "info").stdout.splitlines():
        if ": " not in line:
            continue

        dev, data = line.split(": ", 1)
        result[dev] = dict(re.findall(r'(\w+)="([^"]*)"', data))

    return result

def register(uuid, label):
    if uuid in registry:
        return registry[uuid]["name"]

    base = re.sub(r"[^A-Za-z0-9_-]+", "_", label).strip("_")
    base = base[:40] or "USB_Disk"

    used = {v["name"].lower() for v in registry.values()}
    used.update(n.lower() for v in active.values() for n in v["aliases"])
    name = base
    number = 2

    while name.lower() in used:
        name = base + "_" + str(number)
        number += 1

    registry[uuid] = {
        "name": name,
        "label": label,
        "readonly": True
    }

    atomic(REG, json.dumps(registry, indent=2) + "\n")
    log("REGISTER: %s %s" % (uuid, name))
    return name

def mounted(path):
    with open("/proc/mounts") as f:
        return any(
            len(line.split()) >= 2 and line.split()[1] == path
            for line in f
        )

def mount_options(path):
    with open("/proc/mounts") as f:
        for line in f:
            fields = line.split()
            if len(fields) >= 4 and fields[1] == path:
                return set(fields[3].split(","))
    return set()

def mount_issue(key,part,uuid,message,detail=""):
    mount_issues[(key,part)]={"uuid":uuid,"message":message,"detail":detail[:240]}

def attach(key, part, port, info):
    global counter

    ident = (key, part)
    uuid = info.get("UUID", "").upper()
    fs = supported.get(info.get("TYPE", "").lower())

    if not fs or not re.fullmatch(r"[A-F0-9-]+", uuid):
        message="Unsupported filesystem" if info.get("TYPE") and not fs else "Volume identification unavailable"
        mount_issue(key,part,"",message,info.get("TYPE",""))
        return

    if any(v["uuid"] == uuid for v in active.values()):
        blocked.add(ident)
        mount_issue(key,part,uuid,"Duplicate volume UUID; not mounted")
        log("UUID CONFLICT: /dev/" + part + " " + uuid)
        return

    name = register(uuid, info.get("LABEL", ""))

    while True:
        counter += 1
        path = MOUNTS + "/" + part + "-" + str(counter)
        try:
            os.mkdir(path, 0o000)
            break
        except FileExistsError:
            continue

    # Only an explicit saved RW preference enables writes.
    # New volumes register as read-only; unsupported filesystems never mount.
    writable = registry[uuid].get("readonly") is False

    options = ("rw" if writable else "ro") + ",nosuid,nodev,noexec"

    if fs in ("ntfs3", "vfat", "exfat"):
        options += ",uid=" + uid + ",gid=" + gid + ",umask=022"

    if fs == "ntfs3":
        options += ",iocharset=utf8"

    if fs == "vfat":
        options += ",utf8=1"

    # Never skip journal recovery for a writable ext filesystem.
    # Only a read-only mount may suppress replay to prevent disk writes.
    if fs == "ext4" and not writable:
        options += ",noload"

    r = run("mount", "-t", fs, "-o", options, "/dev/" + part, path)

    if writable and r.returncode and not mounted(path):
        detail=r.stdout
        hint="RW mount failed; trying read-only."
        if fs=="ntfs3":hint="RW mount failed. Check the NTFS disk in Windows (CHKDSK); never force-mount."
        mount_issue(key,part,uuid,hint,detail)
        log("RW MOUNT FAILED: " + name + " " + r.stdout)
        log("FALLBACK RO: " + name)
        options = "ro," + options.split(",", 1)[1]
        if fs == "ext4":
            options += ",noload"
        r = run("mount", "-t", fs, "-o", options, "/dev/" + part, path)

    if r.returncode != 0 or not mounted(path):
        log("MOUNT FAILED: " + part + " " + r.stdout)
        mount_issue(key,part,uuid, "Mount failed. Check NTFS in Windows (CHKDSK)." if fs=="ntfs3" else "Mount failed.",r.stdout)
        if mounted(path):
            raise RuntimeError("Unexpected mounted path after failed mount: "+path)
        os.rmdir(path)
        return

    actual_readonly = "rw" not in mount_options(path)
    if writable and actual_readonly and options.startswith("rw,"):
        log("FALLBACK RO: " + name + " (filesystem mounted read-only)")

    if writable and actual_readonly and ident not in mount_issues:
        mount_issue(key,part,uuid,"Filesystem mounted read-only. Check disk health.")
    if not writable or not actual_readonly:
        mount_issues.pop(ident,None)
    active[ident] = {
        "disk": key,
        "port": port,
        "uuid": uuid,
        "name": name,
        "aliases": {name},
        "path": path,
        "device": "/dev/" + part,
        "fstype": fs,
        "mount_options": options,
        "readonly": actual_readonly
    }

    log("MOUNT USB%d: %s -> %s" % (port, part, name))

def publish(current):
    global applied

    sections = []

    for ident, entry in sorted(active.items()):
        if entry["disk"] in pending:
            continue

        if entry["disk"] not in current:
            continue

        if not mounted(entry["path"]):
            continue

        sections.append(
            "\n[%s]\n"
            "path = %s\n"
            "valid users = nasuser\n"
            "read only = %s\n"
            "guest ok = no\n"
            "browseable = yes\n"
            % (
                entry["name"],
                entry["path"],
                "yes" if entry["readonly"] else "no"
            )
            + (
                "oplocks = yes\nlevel2 oplocks = yes\ndurable handles = no\n"
                if entry["readonly"]
                else "oplocks = no\n"
                     "level2 oplocks = no\n"
                     "durable handles = no\n"
                     "strict sync = yes\n"
                     "sync always = yes\n"
                     "aio read size = 0\n"
                     "use sendfile = yes\n"
            )
        )

    text = "".join(sections)

    if applied == text:
        return True

    previous = read(CONF)
    atomic(CONF, text)

    check = run("testparm", "-s")

    if check.returncode:
        atomic(CONF, previous + "\n" if previous else "")
        log("SAMBA CONFIG ERROR: " + check.stdout)
        return False

    result = run("smbcontrol", "all", "reload-config")

    if result.returncode:
        atomic(CONF, previous + "\n" if previous else "")
        run("smbcontrol", "all", "reload-config")
        log("SAMBA RELOAD ERROR: " + result.stdout)
        return False

    applied = text
    log("SAMBA: shares updated")
    return True

def detach(ident):
    entry = active[ident]
    path = entry["path"]

    if mounted(path):
        result = run("umount", path)

        if result.returncode or mounted(path):
            return False

    try:
        os.rmdir(path)
    except OSError:
        pass

    del active[ident]
    log("UNMOUNT OK: " + entry["name"])
    return True

def live_ports(current):
    return sorted({v["port"] for v in active.values() if v["disk"] in current})

def select_port(port, current):
    global selected, selected_at
    if pending or port not in live_ports(current):
        return False, "Port unavailable or eject in progress"
    selected = port
    selected_at = time.monotonic()
    log("SELECT USB%d" % port)
    return True, "Selected"

def start_eject(port, current):
    global selected
    if pending or port not in live_ports(current):
        return False, "Port unavailable or eject in progress"
    # Count all physical disks in this port, including unmounted or blocked media.
    disks = {k for k, (p, parts) in current.items() if p == port}
    if len(disks) != 1:
        log("EJECT REFUSED: multiple disks on USB%d" % port)
        return False, "Multiple physical disks on port"
    key = next(iter(disks))
    if not any(v["disk"] == key for v in active.values()):
        return False, "No mounted disk"
    selected = port
    pending.add(key)
    led(port, "fast")
    log("EJECT START USB%d" % port)
    return True, "Safe eject started"

def cycle_port(current):
    ports = live_ports(current)
    if not ports:
        return False, "No mounted disk"
    target = ports[0] if selected not in ports else ports[(ports.index(selected)+1) % len(ports)]
    return select_port(target, current)

def buttons(current):
    for filename in sorted(os.listdir(EVENTS)):
        if filename.startswith("."):
            continue
        path = EVENTS + "/" + filename
        value = read(path)
        os.unlink(path)
        if value.isdigit() and not pending:
            if int(value) < 2:
                cycle_port(current)
            elif selected is not None:
                start_eject(selected, current)

def port_token(port, current):
    keys = sorted(k for k, (p, parts) in current.items() if p == port)
    return hashlib.sha256(json.dumps([GENERATION, keys]).encode()).hexdigest()[:32]

def save_preferences(cmd, current):
    port = cmd["port"]
    uid_ = cmd.get("uuid", "")
    match = [v for v in active.values() if v["port"] == port and v["uuid"] == uid_ and v["disk"] in current]
    if pending or len(match) != 1 or uid_ not in registry:
        return False, "Volume unavailable or eject in progress"
    old = registry[uid_]
    name = cmd.get("name")
    mode = cmd.get("mode")
    shape = cmd.get("shape")
    color = cmd.get("color")
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name) or name.lower() in ("global","homes","printers","print$","ipc$"):
        return False, "Share name: 1–64 letters, digits, underscore or hyphen"
    if any(v["name"].lower() == name.lower() for k,v in registry.items() if k != uid_) or any(name.lower() in {n.lower() for n in v["aliases"]} and v["uuid"] != uid_ for v in active.values()):
        return False, "Share name already used"
    if mode not in ("RO","RW") or shape not in ("auto","hdd","ssd","stick","generic") or not isinstance(color,str) or not re.fullmatch(r"#[a-fA-F0-9]{6}", color):
        return False, "Invalid access or appearance"
    if mode == "RW" and match[0]["fstype"] not in supported.values():
        return False, "RW is not supported for this filesystem"
    obj = dict(old, name=name, readonly=(mode=="RO"), appearance={"shape":shape,"color":color})
    if obj != old:
        new = dict(registry)
        new[uid_] = obj
        atomic(REG, json.dumps(new, indent=2) + "\n")
        registry[uid_] = obj
        log("PREFERENCES SAVED: " + name)
    access_changed=old.get("readonly",True)!=obj["readonly"]
    message="Preferences saved."
    if match[0]["name"] != name:message+=" Share name updates when writes finish."
    if access_changed:message+=" Safely eject and reconnect the drive to apply the change."
    return True,message

def apply_names(current):
    # No forced disconnect: Samba reload preserves existing SMB tree connections.
    # Retain historical names for targeted close-share during safe eject.
    global last_rename_check
    if pending or time.monotonic() - last_rename_check < 5:
        return
    changes = [v for v in active.values()
               if v["disk"] in current and mounted(v["path"])
               and registry[v["uuid"]]["name"] != v["name"]]
    if not changes:
        return
    last_rename_check = time.monotonic()
    locks = run("smbstatus", "--locks")
    if locks.returncode:
        return
    for v in changes:
        path = v["path"]
        if any(path + " " in line and "RDONLY" not in line.split(path, 1)[0].split()
               for line in locks.stdout.splitlines()):
            continue
        target = registry[v["uuid"]]["name"]
        if any(other is not v and target.lower() in {n.lower() for n in other["aliases"]}
               for other in active.values()):
            continue
        before = v["name"]
        v["name"] = target
        if publish(current):
            v["aliases"].add(target)
            log("SHARE RENAMED: " + before + " -> " + target)
        else:
            v["name"] = before


def web_commands(current):
    for filename in sorted(os.listdir(COMMANDS))[:16]:
        if not re.fullmatch(r"[a-f0-9]{32}\.json", filename):
            continue
        path = COMMANDS + "/" + filename
        ident = filename[:-5]
        try:
            raw = read(path)
            os.unlink(path)
            cmd = json.loads(raw)
            port = cmd.get("port")
            action = cmd.get("action")
            age = time.time() - cmd.get("time", 0)
            if not isinstance(port, int) or port not in range(1,5) or not 0 <= age < 20:
                ok, msg = False, "Request expired or invalid"
            elif cmd.get("token") != port_token(port,current):
                ok,msg = False,"Device changed; refresh and retry"
            elif action == "select":
                ok,msg=select_port(port,current)
            elif action == "eject":
                ok,msg=start_eject(port,current)
            elif action == "preferences":
                ok,msg=save_preferences(cmd,current)
            else:
                ok,msg=False,"Unknown action"
        except Exception as e:
            ok,msg=False,"Request failed: "+str(e)[:160]
        results.append({"id":ident,"ok":ok,"message":msg})
        if not ok:
            log("WEB REQUEST REFUSED: " + msg)

def publish_state(current):
    # All runtime state is in tmpfs; no recurring NAND writes.
    ports=[]
    for p in range(1,5):
        keys = [k for k,(port, parts) in current.items() if port==p]
        entries = [v for v in active.values() if v["port"]==p]
        safe = bool(keys) and all(k in ejected for k in keys) and not entries
        is_pending = any(k in pending for k in keys) or any(v["disk"] in pending for v in entries)
        ports.append({"port":p,"token":port_token(p,current),"selected":selected==p,
                      "pending":is_pending,"safe":safe,"can_eject":len(keys)==1 and bool(entries) and not pending,
                      "can_select":bool(keys) and bool(entries) and not pending,
                      "devices":[{"device":k[0],"diskseq":k[1],"since":attached_at.get(k,0)} for k in keys],
                      "volumes":[{k:v[k] for k in ("uuid","name","path","device","fstype","readonly")} for v in entries]})
    state={"generation":GENERATION,"time":time.time(),"selected":selected,
             "ports":ports,"events":list(history),"results":list(results)}
    atomic(STATE,json.dumps(state,ensure_ascii=True))
    global last_status_error
    try:
        issues={(key[0],key[1],part):value for (key,part),value in mount_issues.items()}
        data=uniter_status.status(state,registry,current,issues)
        atomic(PUBLIC_STATE,json.dumps(data,ensure_ascii=True,separators=(",",":")),private=True)
    except Exception as exc:
        # Keep the control loop alive; outdated snapshots fail closed in the UI.
        if time.monotonic()-last_status_error>=30 or not last_status_error:
            log("STATUS SNAPSHOT ERROR: "+str(exc)[:160])
            last_status_error=time.monotonic()

def update_leds(current):
    for port in range(1, 5):
        entries = [
            v for v in active.values()
            if v["port"] == port
        ]

        if any(v["disk"] in pending for v in entries):
            mode = "fast"
        elif not entries:
            waiting=any(p==port and k not in ejected and any((k,part) not in blocked for part in parts)
                        for k,(p,parts) in current.items())
            mode = "fast" if waiting else "off"
        elif any(v["disk"] not in current for v in entries):
            mode = "fast"
        elif selected == port:
            mode = "slow"
        else:
            mode = "on"

        led(port, mode)

# Refuse to adopt leftover mounts without checking them.
with open("/proc/mounts") as f:
    if any(MOUNTS + "/" in line for line in f):
        raise RuntimeError("Existing NAS mounts: manual check required")

try:os.unlink(PUBLIC_STATE)
except FileNotFoundError:pass
atomic(CONF, "")

result = run("/etc/init.d/samba4", "start")
if result.returncode:
    raise RuntimeError(result.stdout)

log("Uniter NAS started")

last_eject = 0

while True:
    current = topology()

    for key in current.keys() - last_topology.keys():
        attached_at[key] = int(time.time())
        log("CONNECTED USB%d: %s" % (current[key][0], key[0]))
    for key in last_topology.keys() - current.keys():
        log(("DISCONNECTED" if key in ejected else "UNEXPECTED DISCONNECT") + " USB%d: %s" % (last_topology[key][0],key[0]))
        attached_at.pop(key, None)
    last_topology = current.copy()
    ejected.intersection_update(current)
    blocked = {i for i in blocked if i[0] in current}
    retry = {i: t for i, t in retry.items() if i[0] in current}
    attempts = {i: t for i, t in attempts.items() if i[0] in current}
    mount_issues = {i: t for i, t in mount_issues.items() if i[0] in current}

    if selected is not None and not pending:
        if time.monotonic() - selected_at >= 10:
            log("SELECT TIMEOUT USB%d" % selected)
            selected = None

    buttons(current)
    web_commands(current)
    apply_names(current)

    now = time.monotonic()
    candidates = []

    for key, (port, parts) in current.items():
        if key in ejected or key in pending:
            continue

        for part in parts:
            ident = (key, part)

            if ident in active or ident in blocked:
                continue

            if now < retry.get(ident, 0):
                continue

            retry[ident] = now + (15 if not attempts.get(ident) else 60)
            candidates.append((key, part, port))

    if candidates:
        info = blockinfo()

        for key, part, port in candidates:
            ident=(key,part)
            attempts[ident]=attempts.get(ident,0)+1
            led(port,"fast")
            attach(key, part, port, info.get("/dev/" + part, {}))
            if ident not in active and attempts[ident]>=3:
                blocked.add(ident)
                issue=mount_issues.get(ident,{})
                mount_issue(key,part,issue.get("uuid",""),
                    issue.get("message","Mount unavailable.")+" Retry limit reached; reconnect after checking the drive.",
                    issue.get("detail",""))
                log("MOUNT RETRIES STOPPED: "+part)

    update_leds(current)

    if publish(current):
        # Unexpectedly disconnected disks.
        for ident in list(active):
            if ident[0] not in current:
                detach(ident)

        # Requested safe removal.
        if pending and now - last_eject >= 5:
            last_eject = now

            flushed = run("sync")
            locks = run("smbstatus", "--locks")

            if flushed.returncode == 0 and locks.returncode == 0:
                for key in list(pending):
                    for ident in list(active):
                        if ident[0] != key:
                            continue

                        path = active[ident]["path"]

                        entry = active[ident]
                        mode = mount_options(path)

                        if not mode:
                            log("EJECT WAIT: mount state unknown")
                            continue

                        if "rw" in mode:
                            writers = [
                                line for line in locks.stdout.splitlines()
                                if path in line
                                and "RDONLY" not in
                                    line.split(path, 1)[0].split()
                            ]

                            if writers:
                                log("EJECT WAIT: writable file open")
                                continue

                            if run("sync").returncode:
                                log("EJECT WAIT: sync failed")
                                continue

                            result = run(
                                "mount", "-t", entry["fstype"],
                                "-o", ",".join(
                                    ["remount", "ro"] + [
                                        opt for opt in entry["mount_options"].split(",")
                                        if opt not in ("rw", "ro")
                                    ]
                                ),
                                entry["device"], path
                            )

                            if (
                                result.returncode
                                or "ro" not in mount_options(path)
                            ):
                                log("EJECT WAIT: remount RO failed "
                                    + result.stdout)
                                continue

                            log("EJECT: remount RO OK")

                        if "ro" not in mount_options(path):
                            log("EJECT WAIT: filesystem not RO")
                            continue

                        log("EJECT: closing " + entry["name"])

                        closed = True
                        for name in sorted(entry["aliases"]):
                            if run("smbcontrol", "smbd", "close-share", name).returncode:
                                closed = False
                        if not closed:
                            log("EJECT WAIT: close-share failed")
                            continue

                        if run("sync").returncode:
                            log("EJECT WAIT: sync failed")
                            continue

                        if not detach(ident):
                            log("EJECT WAIT: filesystem busy " + path)

                    if not any(i[0] == key for i in active):
                        pending.discard(key)
                        selected = None
                        if key in current:
                            ejected.add(key)
                            log("SAFE TO REMOVE: " + key[0])

    # Do not keep selection or pending state for a disk that has disappeared.
    for key in list(pending):
        if key not in current and not any(i[0] == key for i in active):
            pending.discard(key)
    if selected is not None and selected not in live_ports(current):
        selected = None
    update_leds(current)
    publish_state(current)
    time.sleep(1)
