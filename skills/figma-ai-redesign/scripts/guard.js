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
const signature={owners,actions,links}
if(op==='inspect')return {file,signature,errors,missing:[...remaining],state}
if(op==='init'){
 if(key(signature)!==key(request.baseline))errors.push('副本与 A 不一致')
}else{
 if(key(owners)!==key(state.owners))errors.push('状态或共享定义变化')
 if(key(links)!==key(state.links))errors.push('组件关联变化')
}
if(errors.length||remaining.size)return {ok:false,errors,missing:[...remaining]}
if(op==='init'||op==='save'){
 if(op==='save' && state.rev!==request.rev)throw Error('进度已更新，请重新读取')
 const rows=Object.entries(nodes),parts=Math.ceil(rows.length/100)
 for(let i=0;i<parts;i++)write('slots'+i,Object.fromEntries(rows.slice(i*100,i*100+100)))
 const next={a:request.a,b:file,parts,owners,links,rev:state?state.rev+1:1,progress:request.progress||{}}
 write('state',next)
}
return {ok:true,count:actions.length,owners:owners.length,links:links.length,state:JSON.parse(read('state')).progress}
