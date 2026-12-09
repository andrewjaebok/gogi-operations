let cloudRows=new Map();
const rowKey=r=>r.kind+'|'+r.record_id;
async function readRows(cols,extra,t){const out=[];for(let offset=0;;offset+=500){const rows=await request('/rest/v1/workspace_records?select='+cols+'&order=kind.asc,record_id.asc&limit=500&offset='+offset+extra,'GET',undefined,t);if(!Array.isArray(rows))throw Error('Invalid database response');out.push(...rows);if(rows.length<500)break;if(offset>=20000)throw Error('Workspace too large for this version.')}return out}
async function loadCloud(){
 const t=await token(),cols='kind,record_id,payload,updated_at';let current;
 if(!cloudRows.size){current=new Map((await readRows(cols,'',t)).map(r=>[rowKey(r),r]))}
 else{const manifest=await readRows('kind,record_id,updated_at','',t),changed=manifest.filter(r=>cloudRows.get(rowKey(r))?.updated_at!==r.updated_at);if(!changed.length&&manifest.length===cloudRows.size&&!homeSyncError){lastCloudCheck=new Date().toISOString();$('#sync-label').textContent='Cloud workspace';return false;}
 if(changed.length>80){current=new Map((await readRows(cols,'',t)).map(r=>[rowKey(r),r]))}
 else{current=new Map(manifest.filter(r=>cloudRows.has(rowKey(r))).map(r=>[rowKey(r),cloudRows.get(rowKey(r))]));for(let i=0;i<changed.length;i+=20){const part=changed.slice(i,i+20),ids=[...new Set(part.map(r=>r.record_id))];const rows=await readRows(cols,'&record_id=in.'+encodeURIComponent('('+ids.map(v=>JSON.stringify(String(v))).join(',')+')'),t);for(const r of part)current.delete(rowKey(r));for(const r of rows)current.set(rowKey(r),r)}}}
 const next=blank(),raw=new Map(),times=new Map();let ack=null;
 for(const row of current.values()){if(row.kind==='activity'&&row.record_id===HOME_ACK){ack=copy(row.payload);continue}if(kinds.includes(row.kind)){next[row.kind].push(row.payload);raw.set(rowKey(row),copy(row.payload));times.set(rowKey(row),row.updated_at)}}
 const validated=validate(next);validated.activity.sort((a,b)=>b.created.localeCompare(a.created));validated.reports.sort((a,b)=>b.created.localeCompare(a.created));validated.suppliers.sort((a,b)=>b.updated.localeCompare(a.updated));db=validated;baseline=copy(db);rawBaseline=raw;recordTimes=times;cloudRows=current;homeAck=ack;lastCloudCheck=new Date().toISOString();homeSyncError=false;$('#sync-label').textContent='Cloud workspace';return true;
}
