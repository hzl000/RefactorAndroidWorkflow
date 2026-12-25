figma.skipInvisibleInstanceChildren=false
const pages=[]
for(const candidate of figma.root.children){
 await candidate.loadAsync()
 if(candidate.findOne(n=>n.name==='INDEX'&&n.getSharedPluginData('androidUI','version')))pages.push(candidate)
}
if(pages.length!==1)throw Error('需唯一设计基准页')
const page=pages[0], ns='androidUI', space='redesignV1'
const idx=page.findAll(n=>n.name==='INDEX' && n.getSharedPluginData(ns,'version'))
if(idx.length!==1) throw Error('需打开包含唯一 INDEX 的设计页')
const index=idx[0], read=k=>index.getSharedPluginData(space,k)
const meta=JSON.parse(index.getSharedPluginData(ns,'version'))
const base=[]
for(let i=0;i<meta.parts;i++) base.push(...JSON.parse(index.getSharedPluginData(ns,'actions'+i)))
const key=JSON.stringify, expected=new Set(base.map(x=>key(x)))
if(meta.v!==1 || !meta.count || expected.size!==meta.count || base.length!==meta.count)throw Error('INDEX 基准异常')
const state=read('state')?JSON.parse(read('state')):null
const file=figma.fileKey
if(!file)throw Error('无法验证文件身份')
const owner=n=>n.type!=='INSTANCE' && n.getSharedPluginData(ns,'owner')
const roots=page.findAll(n=>!!owner(n))
const owners=roots.map(n=>owner(n)).sort(), errors=[], actions=[], links=[], nodes={}
if(!owners.length || new Set(owners).size!==owners.length)errors.push('归属重复或缺失')
for(const n of roots)if(owner(n)!==n.name)errors.push(['归属改名',n.id])
// Freeze A's logical bindings separately from the editable INDEX and live slots.
const frozenRead=k=>page.getSharedPluginData('redesignBaselineV1',k)
const manifest=frozenRead('manifest')
const needsMigration=!!state&&!state.frozen&&!manifest
if(state && (!state.b||!state.a||state.a===file||state.a===state.b))errors.push('进度身份冲突')
if(state && !needsMigration){
 if(!state.frozen||!manifest)throw Error('基准损坏，请恢复备份')
 const info=JSON.parse(manifest),frozen=[]
 if(info.a!==state.a||info.b!==state.b||!Number.isInteger(info.parts)||info.parts<1)throw Error('基准身份错误')
 for(let i=0;i<info.parts;i++)frozen.push(...JSON.parse(frozenRead('actions'+i)))
 if(frozen.length!==info.count||key(frozen)!==key([...expected].sort()))errors.push('INDEX 与原始功能清单不一致')
}else if(!state&&manifest)throw Error('副本进度缺失，禁止重新初始化')
if(needsMigration)errors.push('旧版副本需与 A 核对后迁移')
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
 if(!raw){errors.push(['缺少绑定',n.id]);continue}
 const row=JSON.parse(raw),[root,v,id]=row
 if(scope!==root || (v&&c.name!==v) || !remaining.delete(raw)){errors.push(['归属、变体或重复',n.id,row]);continue}
 if(old&&key(old)!==raw)errors.push(['绑定被替换',n.id])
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
 const token=def?id:key([id,p&&owner(p)])
 if(!byId.has(id)||!required.delete(token)||(old&&old!==id)){errors.push(['动画引用异常',n.id,id]);continue}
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

const locations=Object.fromEntries(roots.map(n=>[owner(n),n.id]))
for(const [id,name] of Object.entries(motionNodes)){
 const n=await figma.getNodeByIdAsync(id)
 if(n&&n.name===name)locations[name]=id
}
// Only return change indicators and node locators, never a copy of the canvas.
const versions={},resources=[],instances=[]
for(const root of [...roots,...page.findAll(n=>n.name.startsWith('ANIM_')&&n.getSharedPluginData(ns,'motion'))]){
 const scope=owner(root)||root.name
 let a=2166136261,b=5381
 function feed(x){
  const text=JSON.stringify(x)
  for(let i=0;i<text.length;i++){
   a=Math.imul(a^text.charCodeAt(i),16777619)
   b=Math.imul(b,33)^text.charCodeAt(i)
  }
 }
 function walk(n){
  const paints=Array.isArray(n.fills)?n.fills:[]
  feed([n.id,n.type,n.name,n.visible,n.opacity,n.width,n.height,n.relativeTransform,
   paints,n.strokes,n.effects,n.cornerRadius,n.strokeWeight,n.layoutMode,n.itemSpacing,
   n.paddingLeft,n.paddingRight,n.paddingTop,n.paddingBottom,n.characters,n.fontName,
   n.fontSize,n.lineHeight,n.letterSpacing,n.textAlignHorizontal,n.vectorPaths,n.exportSettings,
   n.getSharedPluginData(ns,'binding'),n.getSharedPluginData(ns,'motion')])
  if(paints.some(v=>v.type==='IMAGE')||n.type==='VECTOR'||n.exportSettings?.length)
   resources.push([scope,n.id,n.name,n.type])
  if(n.type==='INSTANCE')instances.push([scope,n.id,n.name])
  if('children' in n)for(const child of n.children)walk(child)
  feed('end')
 }
 walk(root)
 versions[scope]=[a>>>0,b>>>0].join('-')
}
return {versions,resources,instances,nodes,file,signature,errors,missing:[...remaining],locations,index:index.id,
 state:state&&{a:state.a,b:state.b,rev:state.rev,progress:state.progress}}
