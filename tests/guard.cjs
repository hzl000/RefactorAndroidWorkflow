const assert=require('node:assert/strict')
const code=require('fs').readFileSync('skills/figma-ai-redesign/scripts/guard.js','utf8')
const run=new (Object.getPrototypeOf(async()=>{}).constructor)('figma','request',code)
function node(name,parent){
 const data=new Map()
 return {name,id:name,parent,type:'FRAME',getSharedPluginData:(n,k)=>data.get(n+k)||'',setSharedPluginData:(n,k,v)=>data.set(n+k,v)}
}
const page=node('page'), index=node('INDEX',page), root=node('STATE_Home',page)
const items=[index,root]
page.findAll=f=>items.filter(f)
const base=['Search','Menu'].map(x=>[root.name,'','ACTION_'+x,'s1'])
function setBase(a){
 index.setSharedPluginData('androidUI','version',JSON.stringify({v:1,count:a.length,parts:1}))
 index.setSharedPluginData('androidUI','actions0',JSON.stringify(a))
}
setBase(base)
root.setSharedPluginData('androidUI','owner',root.name)
for(const row of base){
 const n=node(row[2],root)
 n.setSharedPluginData('androidUI','binding',JSON.stringify(row));items.push(n)
}
const call=(op,args={})=>run({fileKey:'B',currentPage:page},{op,a:'A',b:'B',...args})
;(async()=>{
 const baseline=(await call('inspect')).signature
 assert((await call('init',{baseline})).ok)
 const progress={done:[root.name],issues:[],style:'test',next:'review',visualChecks:{STATE_Home:'test'}}
 assert((await call('save',{rev:1,progress})).ok)
 await assert.rejects(call('save',{rev:1,progress}),/更新/)
 await assert.rejects(call('save',{rev:2,progress:{...progress,done:[]}}),/reopen/)
 await assert.rejects(call('save',{rev:2,progress:{...progress,done:['bad']}}),/未知/)
 assert((await call('save',{rev:2,progress:{...progress,done:[]},reopen:[root.name]})).ok)
 items[2].name='wrong'
 assert((await call('repair')).ok)
 items.pop();setBase(base.slice(0,1))
 assert.equal((await call('check')).ok,false)
 console.log('guard regression passed')
})()
