figma.skipInvisibleInstanceChildren = false;
// Prepend const request = {...}; run as an async Figma Plugin API body.
const page=figma.currentPage, ns='androidUI', space='redesignV1'
const idx=page.findAll(n=>n.name==='INDEX' && n.getSharedPluginData(ns,'version'))
if(idx.length!==1) throw Error('需打开包含唯一 INDEX 的设计页')
const index=idx[0], read=k=>index.getSharedPluginData(space,k)
const write=(k,x)=>index.setSharedPluginData(space,k,JSON.stringify(x))
const meta=JSON.parse(index.getSharedPluginData(ns,'version'))
const base=[]
for(let i=0;i<meta.parts;i++) base.push(...JSON.parse(index.getSharedPluginData(ns,'actions'+i)))
const key=JSON.stringify, expected=new Set(base.map(x=>key(x)))
if(meta.v!==1 || !meta.count || expected.size!==meta.count || base.length!==meta.count)throw Error('INDEX 基准异常')
const op=request.op, state=read('state')?JSON.parse(read('state')):null
const file=figma.fileKey
if(!file)throw Error('无法验证文件身份')
if(op!=='inspect'){
 if(file!==request.b || request.a===file || !request.a)throw Error('禁止写入原稿或未知文件')
 if(op==='init' ? state!==null : (!state || state.a!==request.a || state.b!==file))throw Error('进度身份冲突')
}
const owner=n=>n.type!=='INSTANCE' && n.getSharedPluginData(ns,'owner')
const roots=page.findAll(n=>!!owner(n))
const owners=roots.map(n=>owner(n)).sort(), errors=[], actions=[], links=[], nodes={}
if(!owners.length || new Set(owners).size!==owners.length)errors.push('归属重复或缺失')
for(const n of roots)if(owner(n)!==n.name)errors.push(['归属改名',n.id])
// Freeze A's logical bindings separately from the editable INDEX and live slots.
const frozenRead=k=>page.getSharedPluginData('redesignBaselineV1',k)
const manifest=frozenRead('manifest')
const migrating=op==='migrate'
const needsMigration=!!state&&!state.frozen&&!manifest
if(state && (state.b!==file||!state.a||state.a===file))errors.push('进度身份冲突')
if(migrating&&!needsMigration)throw Error('不能重建已冻结的基准')
if(state && !needsMigration){
 if(!state.frozen||!manifest)throw Error('基准损坏，请恢复备份')
 const info=JSON.parse(manifest),frozen=[]
 if(info.a!==state.a||info.b!==file||!Number.isInteger(info.parts)||info.parts<1)throw Error('基准身份错误')
 for(let i=0;i<info.parts;i++)frozen.push(...JSON.parse(frozenRead('actions'+i)))
 if(frozen.length!==info.count||key(frozen)!==key([...expected].sort()))errors.push('INDEX 与原始功能清单不一致')
}else if(!state&&manifest)throw Error('副本进度缺失，禁止重新初始化')
if(needsMigration&&!migrating)errors.push('旧版副本需与 A 核对后迁移')
if(op==='repair'&&errors.length)return {ok:false,errors}
const previous={}
if(state)for(let i=0;i<state.parts;i++)Object.assign(previous,JSON.parse(read('slots'+i)))
const all=page.findAll(n=>n.type==='INSTANCE'||n.name.startsWith('ACTION_')||n.getSharedPluginData(ns,'binding')||previous[n.id])
const remaining=new Set(expected)
for(const n of all){
 let p=n.parent,c=n
 while(p && p!==page && !owner(p)){c=p;p=p.parent}
 let scope=p && owner(p)
 if(n.type==='INSTANCE'){
  const def=await n.getMainComponentAsync()
  if(!def)errors.push(['失联实例',n.id])
  else links.push(key([scope,def.parent.name,def.name,def.remote,def.id]))
 }
 let raw=n.getSharedPluginData(ns,'binding'),old=previous[n.id]
 if(!raw&&!old&&!n.name.startsWith('ACTION_'))continue
 const hint=raw?JSON.parse(raw):old
 if(!scope && hint && !hint[1]){
  let q=n.parent
  while(q && q!==page && q.name!==hint[0])q=q.parent
  if(q && q!==page)scope=q.name
 }
 if(!raw&&old&&op==='repair'&&n.name===old[2]&&scope===old[0]&&(!old[1]||c.name===old[1])&&expected.has(key(old))){
  raw=key(old);n.setSharedPluginData(ns,'binding',raw)
 }
 if(!raw){errors.push(['缺少绑定',n.id]);continue}
 const row=JSON.parse(raw),[root,v,id]=row
 if(scope!==root || (v&&c.name!==v) || !remaining.delete(raw)){errors.push(['归属、变体或重复',n.id,row]);continue}
 if(old&&key(old)!==raw)errors.push(['绑定被替换',n.id])
 if(n.name!==id && op==='repair'&&old&&key(old)===raw)n.name=id
 if(n.name!==id)errors.push(['名称',n.id,id])
 nodes[n.id]=row;actions.push(raw)
}
links.sort();actions.sort()
// Motion contract v1
const motions=JSON.parse(index.getSharedPluginData(ns,'motions')||'[]')
const byId=new Map(motions.map(m=>[m.id,m]))
if(byId.size!==motions.length)errors.push('重复动画定义')
const required=new Set()
for(const m of motions){
 if(!/^ANIM_[a-zA-Z0-9_]+$/.test(m.id)||!['json','gif','code'].includes(m.format)||!m.uses.length)errors.push(['动画规格',m.id])
 required.add(m.id)
 for(const name of m.uses){
  const token=key([m.id,name])
  if(required.has(token))errors.push(['引用需固定槽位',token])
  required.add(token)
 }
}
const motionNodes={}
for(const n of page.findAll(x=>/^(USE_)?ANIM_[a-zA-Z0-9_]+$/.test(x.name)||x.getSharedPluginData(ns,'motion'))){
 let p=n.parent,inside=false
 while(p&&p!==page&&p.name!=='ANIMATIONS'&&!owner(p)){
  if(p.type==='INSTANCE')inside=true
  p=p.parent
 }
 if(inside)continue
 const def=p&&p.name==='ANIMATIONS',prefix=def?'':'USE_'
 let id=n.getSharedPluginData(ns,'motion')
 const old=state&&state.motionNodes&&state.motionNodes[n.id]
 if(!id&&old&&n.name===prefix+old&&op==='repair'){id=old;n.setSharedPluginData(ns,'motion',id)}
 const token=def?id:key([id,p&&owner(p)])
 if(!byId.has(id)||!required.delete(token)||(old&&old!==id)){errors.push(['动画引用异常',n.id,id]);continue}
 if(n.name!==prefix+id&&op==='repair'&&old===id)n.name=prefix+id
 if(n.name!==prefix+id)errors.push(['动画名称',n.id,id])
 if(def&&!n.findOne?.(x=>x.name==='Preview'&&x.fills&&Array.isArray(x.fills)&&x.fills.some(f=>f.type==='IMAGE'&&f.imageHash)))errors.push(['动画缺预览',id])
 motionNodes[n.id]=id
}
for(const t of required)errors.push(['缺动画',t])
if(state&&key(state.motions||[])!==key(motions))errors.push('动画基准发生变化')
const signature={owners,actions,links,motions}
if(state){
 if(key(owners)!==key(state.owners))errors.push('状态或共享定义变化')
 if(key(links)!==key(state.links))errors.push('组件关联变化')
}
if(op==='inspect')return {file,signature,errors,missing:[...remaining],state,needsMigration}
const freeze=op==='init'||migrating
if(freeze&&key(signature)!==key(request.baseline))errors.push('副本与 A 不一致')
if(errors.length||remaining.size)return {ok:false,errors,missing:[...remaining]}
if(freeze||op==='save'){
 const current=read('state')
 if((state && (!current||JSON.parse(current).rev!==state.rev))||(!state&&current))throw Error('进度冲突')
 let progress=state?state.progress:{}
 if(op==='save'){
  if(state.rev!==request.rev)throw Error('进度已更新，请重新读取')
  const incoming=request.progress
  const list=v=>Array.isArray(v)&&new Set(v).size===v.length&&v.every(x=>owners.includes(x))
  if(!incoming||!list(incoming.done)||!Array.isArray(incoming.issues)||typeof incoming.style!=='string'||typeof incoming.next!=='string')throw Error('进度类型错误、重复或未知归属')
  const removed=(progress.done||[]).filter(x=>!incoming.done.includes(x))
  if(key(removed.sort())!==key((request.reopen||[]).slice().sort()))throw Error('撤销完成项需逐项指定 --reopen')
  progress={...progress,...incoming}
  if(progress.pending&&(!list(progress.pending)||progress.pending.some(x=>progress.done.includes(x))))throw Error('待办与完成项冲突')
  for(const field of ['animations','visualChecks']){
   if(incoming[field]!==undefined){
    if(!incoming[field]||typeof incoming[field]!=='object'||Array.isArray(incoming[field]))throw Error('需按 ID 保存记录')
    progress[field]={...state.progress[field],...incoming[field]}
   }
  }
 }
 const rows=Object.entries(nodes),parts=Math.ceil(rows.length/100)
 const next={a:request.a,b:file,parts,owners,links,motions,motionNodes,frozen:true,rev:state?state.rev+1:1,progress}
 if(freeze){
  if(frozenRead('manifest'))throw Error('已有冻结基准')
  const saveBase=(k,v)=>page.setSharedPluginData('redesignBaselineV1',k,key(v))
  for(let i=0;i<parts;i++)saveBase('actions'+i,actions.slice(i*100,i*100+100))
  saveBase('manifest',{a:request.a,b:file,count:actions.length,parts})
 }
 for(let i=0;i<parts;i++)write('slots'+i,Object.fromEntries(rows.slice(i*100,i*100+100)))
 write('state',next)
}
return {ok:true,rev:JSON.parse(read('state')).rev,motions:motions.length,uses:Object.keys(motionNodes).length-motions.length,count:actions.length,owners:owners.length,links:links.length,state:JSON.parse(read('state')).progress}
