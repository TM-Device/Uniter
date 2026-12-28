from pathlib import Path
import ast,types,re,json
base=Path('Uniter_1.1.1/payload')
tree=ast.parse((base/'usr/sbin/iconnect-nasd.py').read_text())
names={'register','attach','save_preferences','mount_issue'}
nodes=[x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name in names]
nodes += [x for x in tree.body if isinstance(x,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='supported' for t in x.targets)]
def setup(fail=False):
    calls=[];logs=[];mounts={};reg={};active={}
    def run(*args):
        calls.append(args)
        opt=args[4] if args[0]=='mount' else ''
        if fail and opt.startswith('rw,'):return types.SimpleNamespace(returncode=1,stdout='dirty')
        mounts[args[-1]]=set(opt.split(','))
        return types.SimpleNamespace(returncode=0,stdout='')
    env=dict(registry=reg,active=active,blocked=set(),mount_issues={},MOUNTS='/test',REG='/test/registry',uid='1000',gid='1000',counter=0,pending=set(),re=re,json=json,
             os=types.SimpleNamespace(mkdir=lambda *a:None,rmdir=lambda *a:None),atomic=lambda *a:None,
             run=run,mounted=lambda p:p in mounts,mount_options=lambda p:mounts.get(p,set()),log=logs.append)
    exec(compile(ast.Module(body=nodes,type_ignores=[]),'test','exec'),env)
    return env,calls,logs
for fs,expected in [('ntfs','ntfs3'),('vfat','vfat'),('exfat','exfat'),('ext4','ext4'),('ext3','ext4'),('ext2','ext4')]:
    e,c,l=setup()
    e['attach']('disk','sda1',4,{'UUID':'1234567890ABCDEF','TYPE':fs,'LABEL':'TestDisk4TB'})
    assert e['registry']['1234567890ABCDEF']['readonly'] is True
    assert c[0][2]==expected and c[0][4].startswith('ro,')
    assert e['active'][('disk','sda1')]['readonly']
    assert e['save_preferences']({'port':4,'uuid':'1234567890ABCDEF','name':'TestDisk4TB','mode':'RW','shape':'hdd','color':'#ffffff'},{'disk':1})[0]
    e['active'].clear();e['attach']('disk','sda1',4,{'UUID':'1234567890ABCDEF','TYPE':fs,'LABEL':'TestDisk4TB'})
    assert c[-1][4].startswith('rw,') and 'noload' not in c[-1][4] and 'force' not in c[-1][4]
    assert not e['active'][('disk','sda1')]['readonly']
    f,c,l=setup(True)
    f['registry']['1234567890ABCDEF']={'name':'TestDisk4TB','readonly':False}
    f['attach']('disk','sda1',4,{'UUID':'1234567890ABCDEF','TYPE':fs,'LABEL':'TestDisk4TB'})
    assert c[0][4].startswith('rw,') and c[1][4].startswith('ro,')
    if expected=='ext4':assert 'noload' in c[1][4]
    assert f['active'][('disk','sda1')]['readonly'] and any('FALLBACK RO' in x for x in l)
    print(fs,'default RO, user RW, RW failure fallback RO: OK')
e,c,l=setup();e['attach']('disk','sda1',4,{'UUID':'AA','TYPE':'xfs','LABEL':'unsupported'}); assert not c
print('Unsupported disk: not mounted')
