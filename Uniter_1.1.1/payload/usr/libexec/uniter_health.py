"""Small rule-based health assessment; no external dependencies."""
import os, json, time, re

HISTORY="/etc/iconnect-nas/health-history.json"
DAY=86400
RANK={"healthy":0,"unknown":1,"attention":2,"critical":3}
LABELS={"healthy":"Healthy","unknown":"Unknown","attention":"Attention","critical":"Critical"}

def valid(n): return type(n) is int and n>=0
def issue(level,title,detail,action):
    return {"level":level,"title":title,"detail":detail,"action":action}
def group(name, issues, normal, note=""):
    level=max((x["level"] for x in issues),key=RANK.get,default="healthy")
    return {"name":name,"level":level,"summary":normal if not issues else issues[0]["title"],
            "note":note,"issues":issues}

def mount_action(v):
    s=(v.get("mount_issue","")+" "+v.get("mount_detail","")).lower()
    if "duplicate volume uuid" in s:
        return "Disconnect the duplicate safely. Connect only one copy; ask an administrator to assign a unique volume ID if both are needed."
    if "unsupported filesystem" in s:
        return "Use a computer that supports this filesystem. Back up the data before considering a format change; Uniter will not format the drive."
    if "identification unavailable" in s:
        return "Reconnect the drive. If it is still not identified, inspect its partitions on a computer without formatting it."
    if "ntfs" in s or v.get("fs") in ("ntfs","ntfs3") or "chkdsk" in s:
        return "Safely disconnect the drive, check it in Windows (CHKDSK), and reconnect. Back up important files before repairs. Do not force-mount it."
    return "Safely disconnect the drive and check its filesystem on a compatible computer. Back up important files before repairs, then reconnect."

class Health:
    def __init__(self,path=HISTORY):
        self.path=path
        self.history=None
        self.history_error=False
        self.last_attempt=-1e9
        self.nand_key=None
        self.nand_result=None
        self.pressure={}
        self.last_carrier=None
        self.flaps=[]
        self.last_nand=None
        self.correction_streak=0
        self.correction_alert_until=0

    def load(self):
        if self.history is not None:return
        try:
            with open(self.path) as f:d=json.load(f)
            if not isinstance(d,dict) or d.get("schema")!=1 or not isinstance(d.get("baseline"),dict) or not isinstance(d.get("last"),dict):
                raise ValueError("Invalid history")
            if not valid(d.get("saved")):raise ValueError("Invalid history timestamp")
            self.history=d
        except FileNotFoundError:self.history={}
        except (OSError,ValueError,TypeError):
            self.history={};self.history_error=True

    def persist(self,d,mono):
        if mono-self.last_attempt<3600:return
        self.last_attempt=mono
        if self.history_error:return  # Preserve unreadable history for diagnosis.
        temp=self.path+".new"
        try:
            fd=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            try:
                with os.fdopen(fd,"w") as f:
                    json.dump(d,f,separators=(",",":"));f.flush();os.fsync(f.fileno())
                os.replace(temp,self.path)
            finally:
                if os.path.exists(temp):os.unlink(temp)
            self.history=d
        except OSError:self.history_error=True

    def nand(self,n,boot,now,mono):
        key=n.get("time")
        if self.nand_result is not None and key==self.nand_key:return self.nand_result
        self.nand_key=key
        self.load()
        u=n.get("ubi",{})
        sample={k:u.get(k) for k in ("bad_peb_count","reserved_for_bad","max_ec")}
        sample["boot"]=boot
        sample["time"]=int(now)
        sample["corrected"]={p["device"]:p["corrected_bits"] for p in n.get("partitions",[]) if p.get("device") and valid(p.get("corrected_bits"))}
        sample["failures"]={p["device"]:p["ecc_failures"] for p in n.get("partitions",[]) if p.get("device") and valid(p.get("ecc_failures"))}
        b=sample["bad_peb_count"]; reserve=sample["reserved_for_bad"]
        baseline=dict(self.history.get("baseline",{}))
        previous=self.history.get("last",{})
        issues=[]
        for k in ("bad_peb_count","reserved_for_bad","max_ec"):
            if not valid(baseline.get(k)) and valid(sample[k]):baseline[k]=sample[k]
        if n.get("ecc_attention"):
            issues.append(issue("critical","Uncorrectable flash errors detected",
                "The current boot has reported uncorrectable ECC or UBI errors.",
                "Back up the Uniter configuration now. Avoid firmware updates or unnecessary restarts; ask for technical assistance before continuing."))
        if valid(reserve) and reserve==0:
            issues.append(issue("critical","No NAND bad-block reserve reported",
                "UBI reports zero reserved replacement blocks.",
                "Back up the configuration now and arrange a replacement or recovery plan. Do not erase or reformat the internal flash."))
        if valid(b) and valid(baseline.get("bad_peb_count")) and b>baseline["bad_peb_count"]:
            issues.append(issue("attention","Bad-block count increased",
                "Baseline %d; current %d."%(baseline["bad_peb_count"],b),
                "Back up the configuration and monitor whether the count continues to rise. Seek assistance if it keeps increasing."))
        if valid(reserve) and valid(baseline.get("reserved_for_bad")) and reserve<baseline["reserved_for_bad"] and reserve>0:
            issues.append(issue("attention","NAND replacement reserve decreased",
                "Baseline %d; current %d."%(baseline["reserved_for_bad"],reserve),
                "Back up the configuration and monitor the reserve. Arrange a recovery plan if it keeps falling."))
        # Counters reset on reboot, so compare only within the same identified boot.
        # Never sum MTD counters (some layouts overlap).
        prev=self.last_nand or previous
        same=bool(boot and boot==prev.get("boot"))
        increments=[v-prev.get("corrected",{}).get(k,v) for k,v in sample["corrected"].items()] if same else []
        if same and self.last_nand is not None and any(x>0 for x in increments):
            self.correction_streak+=1
        else:self.correction_streak=0
        recent=bool(same and 0<now-prev.get("time",0)<=2*DAY)
        if self.correction_streak>=3 or (recent and any(x>=32 for x in increments)):
            self.correction_alert_until=mono+900
        if self.correction_alert_until>mono:
            issues.append(issue("attention","Repeated flash error correction",
                "Corrected-bit counters are increasing within this boot. This is a conservative trend alert, not a wear-life estimate.",
                "Back up the configuration. Check this view again later; if the alert recurs, seek technical assistance."))
        self.last_nand=sample
        if not (valid(b) and valid(reserve) and n.get("ecc_counters_available") and n.get("log_available")):
            issues.append(issue("unknown","Some NAND health measurements are unavailable",
                "Missing counters or kernel logs cannot be interpreted as zero errors.",
                "Open Technical details. If measurements remain unavailable, ask for technical assistance; do not assume the flash is healthy."))
        if self.history_error:
            issues.append(issue("unknown","NAND history unavailable",
                "The saved baseline could not be read or updated.",
                "Back up the configuration and ask an administrator to inspect health-history.json. Do not delete it just to clear the warning."))
        meaningful=valid(b) and valid(reserve)
        changed=any(valid(sample[k]) and valid(previous.get(k)) and sample[k]!=previous[k] for k in ("bad_peb_count","reserved_for_bad"))
        if meaningful and (not self.history or now-self.history.get("saved",0)>=DAY or changed):
            self.persist({"schema":1,"saved":int(now),"baseline":baseline,"last":sample},mono)
        if self.history_error and not any(x["title"]=="NAND history unavailable" for x in issues):
            issues.append(issue("unknown","NAND history unavailable","The baseline could not be saved.",
                "Back up the configuration and ask an administrator to inspect internal storage."))
        note="Correctable bit errors have been observed. No immediate action is required." if n.get("correction_seen") else ""
        if issues:note="Correctable bit errors have been observed." if n.get("correction_seen") else ""
        result=group("Internal flash storage",issues,"Healthy",note)
        result["baseline"]=baseline
        result["last_saved"]=self.history.get("saved")
        self.nand_result=result
        return result

    def sustained(self,name,condition,mono,seconds):
        if not condition:self.pressure.pop(name,None);return False
        return mono-self.pressure.setdefault(name,mono)>=seconds

    def assess(self,s,network,boot,mono=None,now=None):
        mono=time.monotonic() if mono is None else mono
        now=time.time() if now is None else now
        groups=[]
        files=[]
        if not s.get("samba"):
            files.append(issue("critical","File sharing is not running","The Samba process was not detected.",
                "Wait a few seconds. If it remains stopped, open Settings (LuCI) and ask an administrator to check or restart Samba. Do not unplug disks."))
        events=s.get("events",[])
        for e in reversed(events):
            t=e.get("text","")
            if t.startswith("SAMBA: shares updated"):break
            if t.startswith(("SAMBA CONFIG ERROR","SAMBA RELOAD ERROR")):
                files.append(issue("attention","Share configuration could not be applied","Samba rejected an update.",
                    "Wait for the next update. If the share remains missing, check Recent activity and ask an administrator to inspect Samba."));break
        groups.append(group("File sharing",files,"SMB service running"))
        groups.append(self.nand(s.get("nand",{}),boot,now,mono))
        disks=[]
        for p in s.get("ports",[]):
            if p.get("safe"):continue
            if p.get("pending"):
                wait=next((x.get("text","") for x in reversed(events) if x.get("text","").startswith(("EJECT WAIT:","EJECT START"))),"")
                if wait.startswith("EJECT WAIT: writable file open"):
                    detail="A writable file is still open."
                    action="Finish the transfer and close the open file. Wait until the USB light goes out and Uniter says Safe to remove."
                elif wait.startswith("EJECT WAIT:"):
                    detail=wait
                    action="Do not unplug. Close applications using the drive and wait for Safe to remove. If it stays busy, ask for technical assistance."
                else:
                    detail="Safe removal is in progress."
                    action="Wait until the USB light goes out and Uniter says Safe to remove."
                disks.append(issue("attention","USB %d — eject in progress"%p["port"],detail,action))
                continue
            for d in p.get("disks",[]):
                for v in d.get("volumes",[]):
                    name=v.get("share") or v.get("preferred_name") or v.get("device") or "Drive"
                    if v.get("mount_issue"):
                        disks.append(issue("attention",name+" — "+v["mount_issue"],"The volume needs checking.",mount_action(v)))
                    elif v.get("state")=="not shared" and p.get("action_ready"):
                        disks.append(issue("attention",name+" — not shared","The volume is mounted but not in the active share list.",
                            "Wait for the share update. If it remains unavailable, check File sharing and Recent activity."))
                    elif v.get("mode") and v.get("mode")!=v.get("desired"):
                        disks.append(issue("attention",name+" — access change pending","Preferred access differs from mounted access.",
                            "Safely eject and reconnect the drive to apply the change."))
                for err in s.get("nand",{}).get("usb_errors",[]):
                    if d.get("device") in err.get("devices",[]) and d.get("since",0)>0 and err.get("time",0)>=d["since"]:
                        disks.append(issue("attention","USB %d — disk I/O error"%p["port"],"A kernel storage error was reported for this connection.",
                            "Back up readable files, finish transfers and safely eject. Check the cable, power and drive health on a computer."));break
        for e in reversed(events):
            if e.get("text","").startswith("UNEXPECTED DISCONNECT") and 0<=now-e.get("time",0)<900:
                disks.append(issue("attention","A drive was disconnected unexpectedly",e["text"],
                    "Reconnect and check the filesystem if it was writable. Always use Connect or the eject button and wait for Safe to remove."));break
        groups.append(group("Connected drives",disks,"No mount or I/O alerts","SMART and physical disk health are not measured."))
        mem=s.get("memory",{});avail=mem.get("MemAvailable");total=mem.get("MemTotal");m=[]
        if not valid(avail) or not valid(total) or not total:
            m.append(issue("unknown","Memory measurement unavailable","Available RAM could not be measured.","Wait for a fresh status. If it persists, ask for technical assistance."))
        elif self.sustained("memory",avail<16*1024*1024,mono,30):
            m.append(issue("critical" if avail<8*1024*1024 else "attention","Low available memory",
                "Less than 16 MiB available for at least 30 seconds.",
                "Finish transfers and close unnecessary services or browser sessions. If memory stays low, ask an administrator to investigate; do not interrupt writes."))
        groups.append(group("Memory",m,"Available RAM is sufficient"))
        cpu=[]
        try:load=float(s["load"][0])
        except (ValueError,TypeError,IndexError,KeyError):load=None
        if load is None:
            cpu.append(issue("unknown","System load unavailable","The load average could not be read.","Wait for a fresh status. If it persists, ask for technical assistance."))
        elif self.sustained("load",load>1.5,mono,120):
            cpu.append(issue("attention","Sustained high system load","One-minute load has exceeded 1.5 for at least two minutes on this single-core device.",
                "Let active transfers finish. If load remains high while idle, check running services in LuCI."))
        groups.append(group("System load",cpu,"No sustained high load"))
        net=[];carrier=network.get("carrier")
        if carrier in (0,1):
            if self.last_carrier is not None and carrier!=self.last_carrier:self.flaps.append(mono)
            self.last_carrier=carrier
        self.flaps=[t for t in self.flaps if mono-t<=600]
        if carrier==0:
            net.append(issue("attention","Ethernet link is down","No physical Ethernet carrier detected.",
                "Check the network cable and router/switch port. Do not unplug USB drives based on an offline screen."))
        elif carrier!=1:
            net.append(issue("unknown","Ethernet link state unavailable","Physical link state cannot be read.","Check the network cable and ask for help if the status persists."))
        elif len(self.flaps)>=4:
            net.append(issue("attention","Ethernet link is unstable","At least four link transitions were observed in ten minutes.",
                "Check the Ethernet cable, connectors and router/switch port."))
        groups.append(group("Network",net,"Ethernet connected",("Negotiated link: %s Mbit/s"%network["speed"]) if valid(network.get("speed")) and network["speed"]>0 else "Link speed not available"))
        level=max((g["level"] for g in groups),key=RANK.get)
        return {"level":level,"groups":groups}
