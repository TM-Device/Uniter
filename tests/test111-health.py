import sys,tempfile,copy,json,os
from pathlib import Path
sys.path.insert(0,str(Path('Uniter_1.1.1/payload/usr/libexec').resolve()))
import uniter_health as h
def sample(t=1000000):
    return {"samba":True,"fresh":True,"ports":[],"events":[],"memory":{"MemTotal":250*1024**2,"MemAvailable":150*1024**2},"load":["0.2"],
    "nand":{"time":t,"ubi":{"bad_peb_count":3,"reserved_for_bad":77,"max_ec":5},"partitions":[{"device":"mtd3","corrected_bits":22,"ecc_failures":0}],"ecc_counters_available":True,"log_available":True,"correction_seen":True}}
def assess(a,s,t=1000000,mono=10,carrier=1,boot='boot'):
    r=a.assess(s,{"carrier":carrier,"speed":100},boot,mono,t)
    assert all(x["action"] for g in r["groups"] for x in g["issues"])
    return r
def get(r,name):return next(g for g in r["groups"] if g["name"]==name)
with tempfile.TemporaryDirectory() as d:
    p=d+'/history.json';a=h.Health(p);s=sample()
    r=assess(a,s);assert r["level"]=="healthy" and "No immediate action" in get(r,"Internal flash storage")["note"]
    orig=Path(p).read_bytes();s["nand"]["time"]+=60
    assert assess(a,s,1000060,70)["level"]=="healthy";assert Path(p).read_bytes()==orig
    s["nand"]["time"]+=60;s["nand"]["ubi"]["bad_peb_count"]=4
    assert assess(a,s,1000120,130)["level"]=="attention";assert Path(p).read_bytes()==orig # write rate limit
    s["nand"]["time"]+=3600;assert assess(a,s,1003720,3730)["level"]=="attention"
    b=h.Health(p);s["nand"]["time"]+=1
    assert assess(b,s,1003721,1,boot='new')["level"]=="attention" # first baseline survives new boot
    s["nand"]["ecc_attention"]=True;s["nand"]["time"]+=1
    assert assess(b,s,1003722,2)["level"]=="critical"
with tempfile.TemporaryDirectory() as d:
    a=h.Health(d+'/history.json');s=sample();assess(a,s)
    for i in range(1,4):
        s["nand"]["time"]+=60;s["nand"]["partitions"][0]["corrected_bits"]+=1
        r=assess(a,s,1000000+i*60,10+i*60)
    assert r["level"]=="attention"
    # Boot reset is not a new correction alert.
    b=h.Health(d+'/history.json');s["nand"]["partitions"][0]["corrected_bits"]=0;s["nand"]["time"]+=60
    assert assess(b,s,1000240,10,boot='new')["level"]=="healthy"
    s["nand"]["ubi"]["reserved_for_bad"]=0;s["nand"]["time"]+=60
    assert assess(b,s,1000300,70,boot='new')["level"]=="critical"
with tempfile.TemporaryDirectory() as d:
    a=h.Health(d+'/history.json');s=sample();s["nand"]["ecc_counters_available"]=False
    assert assess(a,s)["level"]=="unknown"
    s["samba"]=False;assert assess(a,s)["level"]=="critical";s["samba"]=True
    s["ports"]=[{"port":3,"disks":[{"volumes":[{"mount_issue":"RW mount failed; check NTFS","fs":"ntfs3","share":"WD"}]}],"action_ready":True}]
    r=assess(a,s);assert "CHKDSK" in get(r,"Connected drives")["issues"][0]["action"]
    s["ports"]=[{"port":3,"pending":True,"disks":[]}];s["events"]=[{"text":"EJECT WAIT: writable file open","time":1000000}]
    assert "Finish the transfer" in get(assess(a,s),"Connected drives")["issues"][0]["action"]
    s["ports"][0]["pending"]=False;s["ports"][0]["safe"]=True
    assert get(assess(a,s),"Connected drives")["level"]=="healthy"
    s["memory"]["MemAvailable"]=4*1024**2;s["load"]=["4"]
    assess(a,s,1000000,100);r=assess(a,s,1000130,230)
    assert get(r,"Memory")["level"]=="critical" and get(r,"System load")["level"]=="attention"
    assert get(assess(a,s,1000131,231,carrier=0),"Network")["level"]=="attention"
with tempfile.TemporaryDirectory() as d:
    p=d+'/history.json';Path(p).write_text('invalid data')
    a=h.Health(p);r=assess(a,sample());assert r["level"]=="unknown" and Path(p).read_text()=="invalid data"
print("PASS: corrected-only healthy; history/write-rate/reboot; NAND trends/critical/unknown; file sharing; NTFS; ejection; memory/load/network; invalid history preserved; next steps")
