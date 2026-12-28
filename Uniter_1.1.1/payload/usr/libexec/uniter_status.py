#!/usr/bin/python3
import os, re, sys, json, time, subprocess
import uniter_health
_health=uniter_health.Health()
ROOT="/tmp/iconnect-nas"
REG="/etc/iconnect-nas/disks.json"
STATE=ROOT+"/state.json"
COMMANDS=ROOT+"/web-commands"
SYS="/sys/class/block"
LED="/sys/class/leds"
STATUS=ROOT+"/public-status.json"
_hw_cache={}
_space_cache={}
_service_cache=(0,False)
_health_cache=(0,{})
_network_cache=(-100,{})

def read(path):
    try:
        with open(path,errors="replace") as f:return f.read().strip()
    except OSError:return ""

def obj(path):
    try:return json.loads(read(path))
    except (ValueError,TypeError):return {}

def num(path):
    try:return int(read(path))
    except ValueError:return None

def running(kind):
    for p in os.listdir("/proc"):
        if not p.isdigit():continue
        if kind=="nas" and "/usr/sbin/iconnect-nasd.py" in read("/proc/"+p+"/cmdline").split("\x00"):return True
        if kind=="samba" and read("/proc/"+p+"/comm")=="smbd":return True
    return False

def led(name):
    base=LED+"/"+name+"/"
    trig=read(base+"trigger")
    if not trig:return {"mode":"unknown"}
    brightness=num(base+"brightness")
    if "[timer]" in trig:
        return {"mode":"timer","on_ms":num(base+"delay_on"),"off_ms":num(base+"delay_off"),"brightness":brightness}
    if "[none]" not in trig and "[default-on]" not in trig:
        return {"mode":"trigger","trigger":trig,"brightness":brightness}
    return {"mode":"on" if brightness else "off","brightness":brightness}

def topology(current):
    ports={p:[] for p in range(1,5)}
    for k in list(_hw_cache):
        if k not in current:del _hw_cache[k]
    for key,(port,parts) in sorted(current.items()):
        dev,seq,path=key
        if key not in _hw_cache or not _hw_cache[key]["bytes"]:
            base=SYS+"/"+dev
            usb=path
            while usb!="/" and not os.path.exists(usb+"/idVendor"):
                usb=os.path.dirname(usb)
            vendor=read(base+"/device/vendor");model=read(base+"/device/model")
            desc=(vendor+" "+model+" "+read(usb+"/product")).lower()
            if any(s in desc for s in ("usb disk","flash drive","thumb drive","usb flash")):
                shape="stick"; inference="Model suggests flash drive"
            elif any(s in desc for s in ("my passport","toshiba external","external usb 3.0")):
                shape="hdd"; inference="Model suggests external HDD"
            elif "ssd" in desc:
                shape="ssd"; inference="Model suggests SSD"
            else:
                shape="generic"; inference="Media type unknown"
            _hw_cache[key]={"device":dev,"diskseq":seq,"vendor":vendor,
                "model":model,"usb_product":read(usb+"/product"),"usb_manufacturer":read(usb+"/manufacturer"),
                "serial":read(usb+"/serial"),"vid":read(usb+"/idVendor"),"pid":read(usb+"/idProduct"),
                "speed":read(usb+"/speed"),"bytes":(num(base+"/size") or 0)*512,
                "logical":num(base+"/queue/logical_block_size"),"physical":num(base+"/queue/physical_block_size"),
                "rotation":num(base+"/queue/rotational"),"removable":num(base+"/removable"),
                "shape":shape,"inference":inference}
        ports[port].append(dict(_hw_cache[key],parts=list(parts)))
    return ports

def capacity(path):
    now=time.monotonic()
    t,values=_space_cache.get(path,(-100,{}))
    if now-t>=10:
        try:
            st=os.statvfs(path)
            values={"total":st.f_blocks*st.f_frsize,"available":st.f_bavail*st.f_frsize}
        except OSError:values={}
        _space_cache[path]=(now,values)
    return values

def samba_running():
    global _service_cache
    now=time.monotonic()
    if not _service_cache[0] or now-_service_cache[0]>=5:
        _service_cache=(now,running("samba"))
    return _service_cache[1]

def nand_critical_event(line):
    # UBI attach summary reports a number, including zero on healthy NAND.
    m=re.search(r"corrupted PEBs:\s*(\d+)",line,re.I)
    if m is not None:
        return int(m.group(1))>0
    return bool(re.search(r"uncorrectable|ecc.*failed|ubi.*(?:error -74|read error|corrupt|read-only mode|error.*(?:read|write|erase))",line,re.I))

def nand_health():
    global _health_cache
    now=time.monotonic()
    if _health_cache[0] and now-_health_cache[0]<60:return _health_cache[1]
    partitions=[]
    try:names=os.listdir("/sys/class/mtd")
    except OSError:names=[]
    for name in sorted(names):
        if not re.fullmatch(r"mtd[0-9]+",name):continue
        path="/sys/class/mtd/"+name+"/"
        partitions.append(dict({"name":read(path+"name") or name,"device":name},
            **{k:num(path+k) for k in ("size","offset","bad_blocks","corrected_bits","ecc_failures","bbt_blocks","ecc_strength")}))
    ubi="/sys/class/ubi/ubi0/"
    metrics={k:num(ubi+k) for k in ("bad_peb_count","reserved_for_bad","max_ec","total_eraseblocks","avail_eraseblocks")}
    recent=[];usb_errors=[];log_ok=False
    try:
        r=subprocess.run(["dmesg"],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors="replace",timeout=3)
        if r.returncode==0:
            log_ok=True
            recent=[x[:250] for x in r.stdout.splitlines() if re.search(r"ubi.*(?:bit.flip|scrub|bad PEB|error)|ecc.*(?:uncorrectable|failed)",x,re.I)]
            try:boot_wall=time.time()-float(read("/proc/uptime").split()[0])
            except (ValueError,IndexError):boot_wall=None
            if boot_wall is not None:
                for line in r.stdout.splitlines():
                    m=re.match(r"^\[\s*([0-9.]+)\]",line)
                    if m and re.search(r"I/O error|Buffer I/O|critical medium error|rejecting I/O|ntfs3.*(?:error|corrupt)",line,re.I):
                        devs=re.findall(r"\b(sd[a-z]+)(?:[0-9]+)?\b",line)
                        if devs:usb_errors.append({"time":boot_wall+float(m.group(1)),"devices":list(set(devs))})

    except (OSError,subprocess.TimeoutExpired):pass
    corrected=[x["corrected_bits"] for x in partitions if x["corrected_bits"] is not None]
    failures=[x["ecc_failures"] for x in partitions if x["ecc_failures"] is not None]
    overlap=False
    spans=sorted((x["offset"],x["offset"]+x["size"]) for x in partitions if x["offset"] is not None and x["size"] is not None)
    if len(spans)!=len(partitions) or any(a[1]>b[0] for a,b in zip(spans,spans[1:])):overlap=True
    # Expose per-partition values, never sum overlapping MTD counters.
    warning=any(x>0 for x in corrected) or any(re.search(r"bit.flip|scrub",x,re.I) for x in recent)
    critical_events=[x for x in recent if nand_critical_event(x)]
    error=any(x>0 for x in failures) or bool(critical_events)
    result={"time":int(time.time()),"partitions":partitions,"ubi":metrics,"overlap":overlap,
            "state":"attention" if error or warning else "no_alert" if failures and log_ok else "unknown",
            "ecc_attention":error,"ecc_counters_available":bool(failures),"correction_counters_available":bool(corrected),"correction_seen":warning,"log_available":log_ok,
            "events":recent[-12:],"critical_events":critical_events[-12:],"usb_errors":usb_errors[-40:]}
    _health_cache=(now,result)
    return result

def mounts():
    result={}
    for line in read("/proc/mounts").splitlines():
        f=line.split()
        if len(f)>=4 and f[1].startswith(ROOT+"/mnt/"):
            result[f[0]]={"path":f[1],"fs":f[2],"mode":"RW" if "rw" in f[3].split(",") else "RO"}
    return result

def shares():
    paths={}
    name=""
    for line in read(ROOT+"/shares.conf").splitlines():
        line=line.strip()
        if line.startswith("[") and line.endswith("]"):name=line[1:-1]
        elif line.startswith("path = ") and name:paths[line[7:].strip()]=name
    return paths

def network_health():
    global _network_cache
    now=time.monotonic()
    if now-_network_cache[0]>=10:
        _network_cache=(now,{"carrier":num("/sys/class/net/eth0/carrier"),"speed":num("/sys/class/net/eth0/speed")})
    return _network_cache[1]

def status(state,reg,physical,issues):
    live=True
    fresh=live and isinstance(state.get("time"),(int,float)) and 0<=time.time()-state["time"]<20
    current=topology(physical);mnt=mounts();sh=shares()
    for path in list(_space_cache):
        if path not in {m["path"] for m in mnt.values()}:del _space_cache[path]
    arr=[]
    for p in range(1,5):
        old=next((x for x in state.get("ports",[]) if x.get("port")==p),{})
        identities={(d["device"],d["diskseq"]) for d in current[p]}
        snap={(d["device"],d["diskseq"]) for d in old.get("devices",[])}
        matched=bool(fresh and identities==snap)
        lamps=led("usb%d:blue"%p)
        row={"port":p,"led":lamps,"selected":bool(matched and old.get("selected")),
             "pending":bool(matched and old.get("pending")),"can_select":bool(matched and old.get("can_select")),
             "can_eject":bool(matched and old.get("can_eject")),"token":old.get("token","") if matched else "",
             "disks":current[p],"safe":False,
             "occupied":bool(current[p] or os.path.exists("/sys/bus/usb/devices/1-1.%d"%p))}
        any_mount=False
        for d in row["disks"]:
            prior=next((x for x in old.get("devices",[]) if x["device"]==d["device"] and x["diskseq"]==d["diskseq"]),{})
            d["since"]=prior.get("since",0) if matched else 0
            d["volumes"]=[]
            for part in d.pop("parts"):
                mount=mnt.get("/dev/"+part)
                item=next((x for x in old.get("volumes",[]) if x.get("device")=="/dev/"+part),{}) if matched else {}
                problem=issues.get((d["device"],d["diskseq"],part),{})
                k=item.get("uuid","") or problem.get("uuid","")
                pref=reg.get(k,{})
                ent={"device":part,"uuid":k,"label":pref.get("label",""),"name":item.get("name",""),
                     "preferred_name":pref.get("name",""),"desired":"RO" if pref.get("readonly",True) else "RW",
                     "appearance":pref.get("appearance",{}),
                     "rw_allowed":bool(k and mount and item.get("fstype") in ("ntfs3","vfat","exfat","ext4")),
                     "state":"unmounted","mount_issue":problem.get("message",""),"mount_detail":problem.get("detail","")}
                if mount:
                    any_mount=True
                    ent.update(mount)
                    ent["share"]=sh.get(mount["path"],"")
                    ent["state"]="shared" if ent["share"] else "not shared"
                    ent.update(capacity(mount["path"]))
                d["volumes"].append(ent)
        row["safe"]=bool(matched and old.get("safe") and not any_mount and lamps["mode"]=="off")
        row["action_ready"]=matched
        arr.append(row)
    mem={}
    for line in read("/proc/meminfo").splitlines():
        fields=line.split()
        if len(fields)>=2 and fields[0] in ("MemTotal:","MemAvailable:"):
            mem[fields[0][:-1]]=int(fields[1])*1024
    try:uptime=int(float(read("/proc/uptime").split()[0]))
    except (ValueError,IndexError):uptime=0
    data={"time":int(state["time"]),"ports":arr,"nas":live,"samba":samba_running(),"fresh":bool(fresh),
        "power_blue":led("power:blue"),"power_red":led("power:red"),"connect_led":led("otb:blue"),
        "memory":mem,"load":read("/proc/loadavg").split()[:3],"uptime":uptime,
        "events":state.get("events",[]),"results":state.get("results",[]),"nand":nand_health()}
    network=network_health()
    try:
        data["health"]=_health.assess(data,network,read("/proc/sys/kernel/random/boot_id"))
    except Exception as exc:
        data["health"]={"level":"unknown","groups":[uniter_health.group("Health monitoring",
            [uniter_health.issue("unknown","Health assessment unavailable",str(exc)[:160],
             "File sharing can still work. Wait for a fresh status; if this persists, ask for technical assistance.")],"")]}
    return data

