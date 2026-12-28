'use strict';
if(location.origin !== 'https://192.0.2.103'){location.replace('https://192.0.2.103/uniter/');}
const $=id=>document.getElementById(id);
const mk=(tag,cls,text)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n};
const button=(text,cls,fn,label)=>{const n=mk('button',cls,text);n.type='button';if(label)n.setAttribute('aria-label',label);n.addEventListener('click',fn);return n};
let latest=null,pollTimer=null,pollBusy=false,epoch=0,requested=null,openDisk=null,portKeys={},heldAt=0,held=false;
let noticeTimer=null,pollController=null,connectionLost=false,healthKey=null;
const lampKeys=new WeakMap();
$('address').textContent=location.hostname;
const mib=n=>Number.isFinite(n)?Math.round(n/1048576)+' MiB':'—';
const capacity=n=>!Number.isFinite(n)||n<=0?'—':n>=1e12?(n/1e12).toFixed(2).replace(/\.00$/,'')+' TB':n>=1e9?(n/1e9).toFixed(1)+' GB':(n/1e6).toFixed(0)+' MB';
const ago=n=>n?new Date(n*1000).toLocaleString('en-GB'):'Unknown';
const duration=n=>Math.floor(n/86400)+'d '+Math.floor(n%86400/3600)+'h '+Math.floor(n%3600/60)+'m';
function notice(text,temporary=false,quiet=false){
    clearTimeout(noticeTimer);
    const msg=$('actionMessage');
    msg.textContent=quiet?text:'';
    msg.hidden=!text||!quiet;
    $('updated').hidden=!!text&&quiet;
    $('banner').textContent=quiet?'':text;
    $('banner').hidden=!text||quiet;
    if(temporary)noticeTimer=setTimeout(()=>notice(''),6000);
}
async function rpc(object,method,args={}){
    if(location.origin!=='https://192.0.2.103'||object!=='uniter')throw Error('Local HTTPS required');
    const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),12000);
    try{
        const res=await fetch('/cgi-bin/uniter-api',{method:'POST',headers:{'Content-Type':'application/json'},cache:'no-store',credentials:'omit',
            body:JSON.stringify({method,args}),signal:controller.signal});
        const data=await res.json();
        if(!res.ok||data.error)throw Error(data.error||'HTTP '+res.status);
        return data;
    }finally{clearTimeout(timeout)}
}
function lamp(el,l,red=false){
    const key=JSON.stringify(l?.mode==='timer'?[l.mode,l.on_ms,l.off_ms,red]:[l,red]);
    if(lampKeys.get(el)===key)return;lampKeys.set(el,key);
    el.className='led off';el.style.animationDuration='';el.style.removeProperty('--timer-duty');el.title=l?.mode||'Unknown';
    if(l?.mode==='on'||l?.mode==='trigger'&&l.brightness)el.className='led on'+(red?' red':'');
    if(l?.mode==='timer'){
        el.className='led '+((l.on_ms||0)<=250?'fast':'slow')+(red?' red':'');
        const period=(l.on_ms||150)+(l.off_ms||150);
        el.style.animationDuration=period+'ms';
    }
}
function getPort(p){return latest?.ports.find(x=>x.port===p)}
function stateText(p){
    if(!latest?.fresh||!p.action_ready)return 'State unavailable';
    if(p.safe)return 'Safe to remove';
    if(p.pending)return 'Ejecting…';
    if(p.selected)return 'Selected';
    if(p.disks.some(d=>d.volumes.some(v=>v.state==='shared')))return 'Connected';
    if(p.disks.some(d=>d.volumes.some(v=>v.mount_issue)))return 'Check drive';
    if(p.disks.length)return 'Not shared';
    return 'Empty';
}
function colorFor(d,v){return /^#[0-9a-f]{6}$/i.test(v?.appearance?.color||'')?v.appearance.color:'#54677b'}
function makeIcon(d,v,shape,color){
    const type=['hdd','ssd','stick','generic'].includes(shape)?shape:d.shape||'generic';
    const n=mk('span','drive-icon '+type);
    n.style.setProperty('--device-color',color||colorFor(d,v));n.setAttribute('aria-hidden','true');return n;
}
function sendAction(p,action,extra={}){
    const port=getPort(p);
    if(!latest?.fresh||!port?.action_ready||requested){notice('Wait for a fresh device state.');return;}
    if(action==='eject'&&!port.can_eject||action==='select'&&!port.can_select){notice('Action not available for this port. Wait for the current operation to finish or select a connected drive.');return;}
    // Reserve the one locally in-flight request before network I/O.
    const token=port.token,requestEpoch=epoch;requested={id:null,time:Date.now(),action};render();
    notice('Sending request…',false,true);
    rpc('uniter','command',{action,port:p,token,...extra}).then(reply=>{
        if(epoch!==requestEpoch)return;
        if(!reply.queued||!reply.id)throw Error('Request not queued');
        requested.id=reply.id;notice('Waiting for NAS…',false,true);
    }).catch(err=>{if(epoch!==requestEpoch)return;requested=null;notice(err.message+'. Check the device state and retry only if the previous action did not complete.');render();});
}
function createCard(p){
    const n=mk('div','drive'+(p.selected?' selected':'')+(p.safe?' detached':''));
    const heading=mk('div','rear-heading-row');
    heading.append(mk('span','port-label','USB '+p.port+(p.port===1?' · REAR':'')));
    if(p.port===1){const l=mk('span','led off');lamp(l,p.led);heading.append(l);}
    n.append(heading);
    if(!p.disks.length){
        n.className='drive-empty';n.append(mk('span','usb-slot'),mk('span','small',p.occupied?'Occupied · no storage':'Empty'));return n;
    }
    const d=p.disks[0],v=d.volumes.find(x=>x.state==='shared')||d.volumes[0];
    let selectTimer;const main=button('','drive-main',()=>{clearTimeout(selectTimer);selectTimer=setTimeout(()=>sendAction(p.port,'select'),300)},'Select USB '+p.port);main.disabled=!p.can_select||!!requested;
    // Details remain accessible even when selection is disabled.
    const title=mk('div','drive-name-row');title.append(makeIcon(d,v,v?.appearance?.shape),mk('span','drive-title',v?.share||v?.name||v?.label||d.model||d.device));
    main.append(title,mk('span','drive-size',capacity(d.bytes)+(p.disks.length>1?' · '+p.disks.length+' devices':'')));
    if(v?.total){const used=Math.max(0,Math.min(100,100*(1-v.available/v.total)));const bar=mk('div','usage');const fill=mk('span');fill.style.width=used+'%';bar.append(fill);main.append(bar,mk('span','drive-size',capacity(v.available)+' free'));}
    main.addEventListener('dblclick',e=>{e.preventDefault();clearTimeout(selectTimer);showInspector(p.port,0,0)});
    n.append(main);
    const footer=mk('div','drive-footer'),mode=mk('span','drive-mode'+(v?.mode==='RW'?' rw':''),v?.mode||'—');
    footer.append(mode,mk('span','drive-state'+(p.pending?' pending':''),stateText(p)));n.append(footer);
    if(v?.share&&v.preferred_name&&v.share!==v.preferred_name)n.append(mk('span','small','Rename pending: '+v.preferred_name+' · close open writes to apply.'));
    if(v?.mode&&v.mode!==v.desired)n.append(mk('span','small','Preferred '+v.desired+' · actual '+v.mode+'. Safely eject and reconnect.'));
    if(v?.mount_issue)n.append(mk('span','small mount-warning',v.mount_issue+' See How are you feeling? for next steps.'));
    const actions=mk('div','drive-actions');
    const info=button('','disk-control info-control',()=>showInspector(p.port,0,0),'Disk details');
    const glyph=mk('span','info-mark');glyph.setAttribute('aria-hidden','true');
    info.append(glyph);info.title='Disk details';actions.append(info);
    const eject=button('','disk-control',()=>sendAction(p.port,'eject'),'Safely eject USB '+p.port);eject.dataset.eject=String(p.port);eject.append(mk('span','eject-mark'));eject.disabled=!p.can_eject||!!requested;
    actions.append(eject);n.append(actions);return n;
}
function servingText(s){
    if(!s?.fresh||!s.nas||!s.samba)return '';
    let total=0;
    for(const p of s.ports)for(const d of p.disks)for(const v of d.volumes){
        if(v.state!=='shared')continue;
        if(!Number.isFinite(v.total)||v.total<=0)return '';
        total+=v.total;
    }
    const units=total>=1e12?'TB':'GB';
    const value=total/(units==='TB'?1e12:1e9);
    const digits=units==='GB'&&value>0&&value<0.1?3:2;
    const formatted=value.toFixed(digits).replace(/\.?0+$/,'');
    const text='Serving '+(formatted||'0')+' '+units;
    const free=s.ports.some(p=>p.occupied===false&&!p.disks.length);
    return text+(free?'. Plug in for more.':'.');
}
function render(){
    if(!latest)return;
    const serving=servingText(latest);
    $('serving').textContent=serving;
    $('serving').hidden=!serving;
    updateHealthBadge();
    const power=latest.power_red?.brightness?latest.power_red:latest.power_blue;lamp($('power'),power,!!latest.power_red?.brightness);lamp($('otb'),latest.connect_led);

    latest.ports.forEach(p=>{
        if(p.port!==1)lamp($('led'+p.port),p.led);
        const wire=$('wire'+p.port);wire.classList.toggle('empty',!p.disks.length);wire.classList.toggle('detached',p.safe);
        wire.classList.toggle('selected',p.selected);wire.classList.toggle('live-route',p.disks.length>0&&!p.safe);
        const key=JSON.stringify([p,!!requested,latest.fresh]);if(portKeys[p.port]!==key){
            const cell=$('port'+p.port);cell.replaceChildren(createCard(p));portKeys[p.port]=key;
        }
    });
    $('connect').disabled=!latest.fresh||!!requested||!latest.ports.some(p=>p.can_select);
    $('updated').textContent='Updated '+new Date(latest.time*1000).toLocaleTimeString('en-GB');
    if(!$('health').hidden)renderHealth();
    if(openDisk){
        const p=getPort(openDisk.port);
        $('preferences').querySelector('button[type=submit]').disabled=!!requested||!latest.fresh||p?.token!==openDisk.token||!p.can_select||!openDisk.uuid;
        if(p?.token!==openDisk.token)notice('Device changed. Close details and reopen.');
        else {const d=p.disks[openDisk.di],v=d?.volumes[openDisk.vi];
            if(d&&v)facts($('facts'),[['Capacity',capacity(d.bytes)],['Free space',capacity(v.available)],['File system',v.fs||'Unknown'],['Volume UUID',v.uuid||'Unknown'],['Current access',v.mode||'Unmounted'],['Status',stateText(p)],...(v.mount_issue? [['Mount warning',v.mount_issue],['Mount detail',v.mount_detail||'See recent activity']]:[])]);
        }
    }
}
const healthLabels={healthy:'Healthy',unknown:'Unknown',attention:'Attention',critical:'Critical'};
function healthData(){
    if(!latest?.fresh)return {level:'unknown',groups:[{name:'Device status',level:'unknown',summary:'Status unavailable',issues:[{level:'unknown',title:'Connection lost or stale status',detail:'Current device state is not confirmed.',action:'Check the network and wait for a fresh status. Do not remove disks based on this screen.'}]}]};
    if(latest.health&&healthLabels[latest.health.level]&&Array.isArray(latest.health.groups))return latest.health;
    return {level:'unknown',groups:[{name:'Health monitoring',level:'unknown',summary:'Assessment unavailable',issues:[{level:'unknown',title:'Health assessment unavailable',detail:'No interpreted health report was received.',action:'Refresh Uniter. If it persists, ask for technical assistance.'}]}]};
}
function updateHealthBadge(){
    const h=healthData();
    $('healthBadge').textContent='● '+healthLabels[h.level];
    $('healthBadge').className='small health-'+h.level;
}
function renderHealthGroups(h){
    const key=JSON.stringify(h);if(key===healthKey)return;healthKey=key;
    $('healthOverview').replaceChildren(...h.groups.map(g=>{
        const row=mk('div','health-group');
        const head=mk('div','health-group-head');
        head.append(mk('strong','',g.name),mk('span','health-'+g.level,healthLabels[g.level]||'Unknown'));
        row.append(head);
        if(g.note)row.append(mk('div','small',g.note));
        if(!g.issues?.length)row.append(mk('div','small',g.summary||'No action required.'));
        for(const i of g.issues||[]){
            const box=mk('div','health-issue health-border-'+i.level);
            box.append(mk('strong','health-'+i.level,i.title),mk('div','small',i.detail),
                mk('div','health-action','What to do: '+i.action));row.append(box);
        }
        return row;
    }));
}
function activityAction(t){
    if(/EJECT WAIT: writable file open/i.test(t))return 'Finish the transfer and close the open file. Wait for Safe to remove.';
    if(/EJECT WAIT|EJECT REFUSED|UNMOUNT.*FAIL/i.test(t))return 'Do not unplug. Close applications using the drive and wait for Safe to remove; seek help if it persists.';
    if(/UNEXPECTED DISCONNECT/i.test(t))return 'Reconnect and check the filesystem if it was writable.';
    if(/RW MOUNT FAILED|FALLBACK RO|MOUNT FAILED|MOUNT RETRIES STOPPED/i.test(t))return 'Check the drive on a compatible computer; back up before repairs and reconnect. Do not force-mount.';
    if(/UUID CONFLICT/i.test(t))return 'Connect only one copy of this volume; ask for help if both are needed.';
    if(/SAMBA.*ERROR/i.test(t))return 'Wait for a share update. If unavailable, ask an administrator to inspect Samba.';
    if(/WEB REQUEST REFUSED/i.test(t))return 'Refresh device state and check the requested settings before retrying.';
    if(/FAIL|WAIT|REFUSED|ERROR|UNEXPECTED/i.test(t))return 'Check current device status and ask for help if the problem persists.';
    return '';
}
function renderHealth(){
    const h=healthData();
    const messages={healthy:"I'm feeling good!",unknown:"I can't check everything yet.",attention:"I need a little help.",critical:"I need your attention!"};
    $('healthWord').textContent=messages[h.level];$('healthWord').className='health-word health-'+h.level;
    renderHealthGroups(h);
    $('services').textContent=!latest?.fresh?'Waiting for current status.':h.level==='healthy'?'Everything is working. No action required.':'See the advice below.';
    const total=latest?.memory?.MemTotal,used=total-latest?.memory?.MemAvailable;
    $('memory').textContent=mib(used)+' / '+mib(total);$('memoryBar').style.width=total?Math.max(0,Math.min(100,used/total*100))+'%':'0%';
    $('load').textContent=latest?.load?.[0]||'—';$('uptime').textContent=duration(latest?.uptime||0);
    const nand=latest?.nand||{},ubi=nand.ubi||{};
    const metric=n=>Number.isFinite(n)?String(n):'Not exposed';
    const flash=h.groups.find(g=>g.name==='Internal flash storage');
    $('nandBadge').textContent=healthLabels[flash?.level]||'Unknown';
    $('nandBadge').className='small health-'+(flash?.level||'unknown');
    facts($('nandFacts'),[['UBI bad blocks',metric(ubi.bad_peb_count)],['Reserved bad-block PEBs',metric(ubi.reserved_for_bad)],['Maximum erase count',metric(ubi.max_ec)],['ECC errors',nand.ecc_attention?'Observed':!nand.ecc_counters_available?'Counters not exposed':'No alert observed'],['Correctable bit errors',nand.correction_seen?'Observed':!nand.correction_counters_available?'Counters not exposed':'None observed in available data'],['Last sample',ago(nand.time)],['Baseline bad blocks',metric(flash?.baseline?.bad_peb_count)],['Baseline reserve',metric(flash?.baseline?.reserved_for_bad)],['History saved',ago(flash?.last_saved)]]);
    $('nandPartitions').replaceChildren(...(nand.partitions||[]).map(m=>{
        const row=mk('div','nand-part');row.append(mk('strong','',m.device+' · '+m.name),mk('div','small','Corrected bits: '+metric(m.corrected_bits)+' · ECC failures: '+metric(m.ecc_failures)+' · Bad blocks: '+metric(m.bad_blocks)));return row;
    }));
    $('nandEvents').replaceChildren(...(nand.events||[]).map(e=>mk('div','small nand-event',e)));
    $('events').replaceChildren(...(latest?.events||[]).slice().reverse().map(e=>{
        const row=mk('div','log-line');row.append(mk('span','log-time',ago(e.time)),mk('span','log-dot'+(/FAIL|WAIT|REFUSED|ERROR|UNEXPECTED/i.test(e.text)?' wait':'')),mk('span','log-text',e.text));const action=activityAction(e.text);if(action)row.append(mk('div','log-advice',action));return row;
    }));
}
function invalidate(){
    if(!latest){updateHealthBadge();if(!$('health').hidden)renderHealth();return;}
    latest.fresh=false;
    latest.ports.forEach(p=>{p.action_ready=false;p.can_eject=false;p.can_select=false;p.safe=false;p.selected=false;p.pending=false;p.led={mode:'unknown'};});
    latest.power_blue={mode:'unknown'};latest.power_red={mode:'unknown'};latest.connect_led={mode:'unknown'};
    render();
}
async function poll(){
    if(pollBusy||document.hidden)return;
    clearTimeout(pollTimer);
    pollBusy=true;
    const controller=new AbortController();pollController=controller;
    const timeout=setTimeout(()=>controller.abort(),8000);
    try{
        const res=await fetch('/cgi-bin/uniter-status',{method:'GET',cache:'no-store',credentials:'omit',signal:controller.signal});
        const data=await res.json();
        if(document.hidden||controller.signal.aborted)return;
        if(!res.ok||data.error||!Array.isArray(data.ports)||data.ports.length!==4||!data.fresh)throw Error('Invalid or stale status');
        latest=data;
        if(connectionLost){connectionLost=false;notice(requested?'Waiting for NAS…':'',false,!!requested);}
        if(requested?.id){
            const r=data.results?.find(x=>x.id===requested.id);
            if(r){
                const action=requested.action;requested=null;
                const reconnect=r.ok&&action==='preferences'&&r.message.includes('Safely eject and reconnect');
                notice(r.ok?r.message:r.message+'. Check the drive or settings and retry only when ready.',!reconnect,r.ok);
                if(r.ok&&action==='preferences')closeInspector();
            }
            else if(Date.now()-requested.time>25000){requested=null;notice('Request acknowledgement timed out; inspect actual device state before retrying.');}
        }
        render();
    }catch(err){
        if(!document.hidden){connectionLost=true;invalidate();if(requested&&Date.now()-requested.time>25000)requested=null;
            notice('Connection lost. Check the network connection and wait for a fresh status. Do not remove disks based on this screen.');}
    }finally{
        clearTimeout(timeout);pollBusy=false;pollController=null;
        if(!document.hidden)pollTimer=setTimeout(poll,controller.signal.aborted?0:1500);
    }
}
document.addEventListener('visibilitychange',()=>{
    clearTimeout(pollTimer);
    if(document.hidden){if(pollController)pollController.abort();return;}
    invalidate();poll();
});
function facts(node,items){node.replaceChildren(...items.map(([a,b])=>{const c=mk('div','disk-fact');c.append(mk('span','small',a),mk('strong','',String(b??'Unknown')));return c;}))}
function showInspector(port,di,vi){
    const p=getPort(port),d=p?.disks[di],v=d?.volumes[vi];if(!d||!v)return;
    openDisk={port,di,vi,uuid:v.uuid,token:p.token};
    $('stage').hidden=true;$('inspector').hidden=false;
    $('diskTitle').textContent='USB '+port+' · '+(v.share||v.label||d.model||d.device);
    const choices=[];p.disks.forEach((disk,i)=>disk.volumes.forEach((vol,j)=>{if(p.disks.length>1||disk.volumes.length>1)choices.push(button((vol.share||vol.device)+(i===di&&j===vi?' ✓':''),'',()=>showInspector(port,i,j)));}));
    $('volumeChoices').replaceChildren(...choices);
    facts($('facts'),[['Capacity',capacity(d.bytes)],['Free space',capacity(v.available)],['File system',v.fs||'Unknown'],['Volume UUID',v.uuid||'Unknown'],['Current access',v.mode||'Unmounted'],['Status',stateText(p)],...(v.mount_issue? [['Mount warning',v.mount_issue],['Mount detail',v.mount_detail||'See recent activity']]:[])]);
    facts($('hardware'),[['Manufacturer / model',[d.vendor,d.model].filter(Boolean).join(' ')||'Unknown'],['USB product',d.usb_product||'Unknown'],['Media type (inferred)',d.inference],['USB link',d.speed?d.speed+' Mbit/s':'Unknown'],['Serial number',d.serial||'Not exposed'],['USB VID:PID',d.vid&&d.pid?d.vid+':'+d.pid:'Unknown'],['Sector sizes',d.logical&&d.physical?d.logical+' / '+d.physical+' B':'Unknown'],['Rotational / removable flag',String(d.rotation??'?')+' / '+String(d.removable??'?')],['Partition table','Not measured'],['SMART / temperature','Not measured'],['Last connected',ago(d.since)]]);
    const f=$('preferences');f.hidden=!v.uuid;
    f.elements.share.value=v.preferred_name||v.name||v.share||'';
    f.elements.mode.value=v.desired;f.elements.mode.querySelector('option[value=RW]').disabled=!v.rw_allowed;
    f.elements.shape.value=v.appearance?.shape||'auto';f.elements.color.value=colorFor(d,v);
    $('hardware').hidden=true;$('appearance').hidden=true;preview();render();
}
function preview(){
    if(!openDisk)return;const d=getPort(openDisk.port)?.disks[openDisk.di];if(!d)return;
    const f=$('preferences'),v=d.volumes[openDisk.vi],shape=f.elements.shape.value;
    const icon=makeIcon(d,v,shape,f.elements.color.value);
    $('preview').className=icon.className;$('preview').style.setProperty('--device-color',f.elements.color.value);
}
function closeInspector(){openDisk=null;$('inspector').hidden=true;$('stage').hidden=false;}
$('closeInspector').onclick=closeInspector;
document.addEventListener('keydown',e=>{
    if(e.key==='Escape'&&!$('inspector').hidden){
        e.preventDefault();
        closeInspector();
    }
});
$('hardwareToggle').onclick=()=>$('hardware').hidden=!$('hardware').hidden;
$('appearanceToggle').onclick=()=>$('appearance').hidden=!$('appearance').hidden;
$('preferences').elements.shape.onchange=preview;$('preferences').elements.color.oninput=preview;
$('preferences').onsubmit=e=>{
    e.preventDefault();if(!openDisk)return;const f=e.currentTarget;
    if(getPort(openDisk.port)?.token!==openDisk.token){notice('Device changed; reopen details.');return;}
    sendAction(openDisk.port,'preferences',{uuid:openDisk.uuid,name:f.elements.share.value.trim(),mode:f.elements.mode.value,shape:f.elements.shape.value,color:f.elements.color.value});
};
$('healthButton').onclick=()=>{$('health').hidden=!$('health').hidden;if(!$('health').hidden)renderHealth();};
$('settingsButton').onclick=()=>window.open('/cgi-bin/luci/','_blank','noopener,noreferrer');
function showHome(){
    openDisk=null;
    $('inspector').hidden=true;
    $('health').hidden=true;
    $('stage').hidden=false;
}
$('homeButton').onclick=showHome;
function cycle(){const ports=latest?.ports.filter(p=>p.can_select).sort((a,b)=>a.port-b.port)||[];if(ports.length){const i=ports.findIndex(p=>p.selected);sendAction(ports[(i+1)%ports.length].port,'select');}}
const connect=$('connect');
connect.addEventListener('pointerdown',e=>{if(e.button!==0)return;heldAt=performance.now();held=false;connect.setPointerCapture(e.pointerId)});
connect.addEventListener('pointerup',()=>{if(heldAt&&performance.now()-heldAt>=2000){held=true;const p=latest?.ports.find(p=>p.selected);if(p)sendAction(p.port,'eject');else notice('Select a disk first.');}heldAt=0});
connect.addEventListener('pointercancel',()=>{heldAt=0;held=false});
connect.addEventListener('click',()=>{if(held){held=false;return;}cycle()});

poll();
