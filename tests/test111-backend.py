import ast,types,sys,json,time,subprocess,os,pathlib,tempfile
from unittest.mock import patch
p=pathlib.Path("Uniter_1.1.1/payload")
sys.path.insert(0,str((p/"usr/libexec").resolve()))
# Test status output against synthetic physical state and actual mounted/withdrawn data.
ns={"__name__":"test"}
exec(compile((p/"usr/libexec/uniter_status.py").read_text(),"snapshot","exec"),ns)
key=("sda","9","/test/usb")
physical={key:(2,["sda1"])}
ns["topology"]=lambda _: {i:([{"device":"sda","diskseq":"9","parts":["sda1"],"bytes":4000000000000}] if i==2 else []) for i in range(1,5)}
ns["mounts"]=lambda:{"/dev/sda1":{"path":"/tmp/iconnect-nas/mnt/sda1-1","fs":"ntfs3","mode":"RW"}}
ns["shares"]=lambda:{"/tmp/iconnect-nas/mnt/sda1-1":"WD"}
ns["capacity"]=lambda p:{"total":4e12,"available":3e12}
ns["samba_running"]=lambda:True
ns["nand_health"]=lambda:{"state":"attention"}
ns["_health"]=types.SimpleNamespace(assess=lambda *a:{"level":"healthy","groups":[]})
ns["led"]=lambda name:{"mode":"off"}
state={"time":time.time(),"ports":[{"port":2,"devices":[{"device":"sda","diskseq":"9","since":42}],"volumes":[{"device":"/dev/sda1","uuid":"AA","name":"WD","fstype":"ntfs3"}],"token":"a"*32,"can_select":True,"can_eject":True}],"events":[],"results":[]}
reg={"AA":{"name":"WD","readonly":False}}
s=ns["status"](state,reg,physical,{})
v=s["ports"][1]["disks"][0]["volumes"][0]
assert v["state"]=="shared" and v["mode"]=="RW" and s["ports"][1]["can_eject"] and not s["ports"][1]["safe"] and "known" not in s
state["ports"][0].update(safe=True,can_select=False,can_eject=False,volumes=[])
ns["mounts"]=lambda:{}
s=ns["status"](state,reg,physical,{("sda","9","sda1"):{"uuid":"AA","message":"Mount failed","detail":"dirty"}})
assert s["ports"][1]["safe"] and s["ports"][1]["disks"][0]["volumes"][0]["mount_issue"]=="Mount failed"
state["ports"][0]["devices"][0]["diskseq"]="10"
s=ns["status"](state,reg,physical,{})
assert not s["ports"][1]["safe"] and not s["ports"][1]["action_ready"]
print("Snapshot identity, RW, safe state, stale device, mount warning: OK")
# Test NAND logic only with read-only mocks.
ns={"__name__":"nand"}
exec(compile((p/"usr/libexec/uniter_status.py").read_text(),"nand","exec"),ns)
values={"/sys/class/mtd/mtd0/size":917504,"/sys/class/mtd/mtd0/offset":0,"/sys/class/mtd/mtd0/corrected_bits":22,"/sys/class/mtd/mtd0/ecc_failures":0,"/sys/class/ubi/ubi0/bad_peb_count":3}
ns["num"]=lambda path:values.get(path)
ns["read"]=lambda path:"u-boot"
with patch.object(ns["os"],"listdir",return_value=["mtd0","mtd0ro"]),patch.object(ns["subprocess"],"run",return_value=types.SimpleNamespace(returncode=0,stdout="ubi0: fixable bit-flip detected at PEB 1214\nubi0: scrubbed PEB 1214")) as mock:
    n=ns["nand_health"]();assert n["state"]=="attention" and n["correction_seen"] and not n["ecc_attention"] and n["ubi"]["bad_peb_count"]==3
    assert ns["nand_health"]()==n and mock.call_count==1
print("NAND correction monitoring, cached refresh, missing metrics: OK")
# Generated share settings without modifying a running Samba.
tree=ast.parse((p/"usr/sbin/iconnect-nasd.py").read_text())
f=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=="publish")
out={}
entry={"disk":"disk","path":"/test","name":"WD","readonly":False}
env=dict(active={1:entry},pending=set(),mounted=lambda p:True,applied=None,CONF="/testconf",read=lambda p:"",atomic=lambda p,t:out.update(text=t),run=lambda *a:types.SimpleNamespace(returncode=0,stdout=""),log=lambda _:None)
exec(compile(ast.Module(body=[f],type_ignores=[]),"shares","exec"),env)
assert env["publish"]({"disk"})
for option in ("oplocks = no","level2 oplocks = no","durable handles = no","strict sync = yes","sync always = yes","aio read size = 0","use sendfile = yes"):assert option in out["text"]
entry["readonly"]=True;assert env["publish"]({"disk"})
assert "read only = yes" in out["text"] and "oplocks = yes" in out["text"] and "durable handles = no" in out["text"]
print("Samba RW/RO profile and write safety parameters: OK")
# CGI actual subprocess with isolated temporary test file (not the real target).
with tempfile.TemporaryDirectory(dir=".") as t:
    t=pathlib.Path(t).resolve();snap=t/"status.json";snap.write_text(json.dumps({"time":int(time.time()),"fresh":True},separators=(",",":")))
    script=t/"cgi";script.write_text((p/"www/cgi-bin/uniter-status").read_text().replace("/tmp/iconnect-nas/public-status.json",str(snap)))
    e=dict(os.environ,REMOTE_ADDR="192.0.2.125",SERVER_ADDR="192.0.2.103",SERVER_PORT="443",HTTPS="on",HTTP_HOST="192.0.2.103",REQUEST_METHOD="GET",QUERY_STRING="",PATH_INFO="",HTTP_ORIGIN="",HTTP_SEC_FETCH_SITE="same-origin")
    def check(code,**kw):
        r=subprocess.run(["sh",str(script)],env=dict(e,**kw),stdout=subprocess.PIPE,stderr=subprocess.PIPE);assert r.returncode==0,(r.stdout,r.stderr)
        assert r.stdout.startswith(("Status: "+code).encode()),(r.stdout,r.stderr)
    check("200");check("403",REMOTE_ADDR="203.0.113.8");check("403",HTTP_SEC_FETCH_SITE="cross-site");check("403",HTTP_HOST="evil");check("405",REQUEST_METHOD="POST")
    snap.write_text('{"time":1,"fresh":true}');check("503")
    snap.unlink();check("503")
print("CGI live-file access, scope, stale/missing snapshot: OK")
