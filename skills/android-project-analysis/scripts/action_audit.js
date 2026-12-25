// Run as the body of an async Figma Plugin API call on the design page.
figma.skipInvisibleInstanceChildren = false;
const ns = "androidUI"
const page = figma.currentPage
const indexes = page.findAll(node => node.name === "INDEX" && node.getSharedPluginData(ns, "version"))
if (indexes.length !== 1) throw Error("Expected one protected INDEX")
const index = indexes[0]
const version = JSON.parse(index.getSharedPluginData(ns, "version"))
const expected = new Set()
for (let i = 0; i < version.parts; i++) {
  const rows = JSON.parse(index.getSharedPluginData(ns, "actions" + i))
  for (const row of rows) expected.add(JSON.stringify(row))
}
if (version.v !== 1 || !version.count || expected.size !== version.count) {
  throw Error("Incomplete or duplicated action baseline")
}
const errors = []
const observed = []
const scopeNames = new Set()
function isOwner(n) {
  return n.type !== "INSTANCE" && !!n.getSharedPluginData(ns, "owner")
}
for (const node of page.findAll(isOwner)) {
  const owner = node.getSharedPluginData(ns, "owner")
  if (owner !== node.name || scopeNames.has(owner)) errors.push(["owner", node.id, owner])
  scopeNames.add(owner)
}
const candidates = page.findAll(n => n.name.startsWith("ACTION_") || !!n.getSharedPluginData(ns, "binding"))
for (const node of candidates) {
  const raw = node.getSharedPluginData(ns, "binding")
  if (!raw) {
    errors.push(["missing metadata", node.id, node.name])
    continue
  }
  const [owner, variant, action, slot] = JSON.parse(raw)
  let parent = node.parent
  let child = node
  while (parent && parent !== page && !isOwner(parent) && parent.name !== owner) {
    child = parent
    parent = parent.parent
  }
  if (!parent || parent.name !== owner || (variant && child.name !== variant)) {
    errors.push(["scope", node.id, owner, variant])
  }
  if (node.name !== action) errors.push(["name", node.id, node.name, action])
  if (!expected.delete(raw)) errors.push(["unexpected or duplicate", node.id, raw])
  observed.push([owner, variant, action, slot])
}
const op='inspect',state=null,key=JSON.stringify,owner=n=>isOwner(n)?n.getSharedPluginData(ns,'owner'):null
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
return {motions,motionNodes,count: observed.length, owners: scopeNames.size, errors, missing: Array.from(expected), observed}
