"""Keep unresolved choices independent of the working tree commit."""
import json
from source_version import git

def reviewed(project,folder,decision,head):
    scope=decision['scope']
    if head==scope['remoteCommit']:return
    path=folder/'integration-review.json'
    if not path.exists():raise ValueError('需复核实际合并差异')
    data=json.loads(path.read_text())
    if (data.get('scope')!=scope or data.get('current')!=head or
        data.get('decisions')!=decision['decisions'] or data.get('approvedUpdates')!=decision['approvedUpdates']
        or not str(data.get('evidence') or '').strip()):
        raise ValueError('实际合并复核与本轮不符')
    for k in ('baseline','remoteCommit'):
        files=git(project,'diff','--no-renames','--name-only',scope[k],head).splitlines()
        if data.get(k+'Files')!=files:raise ValueError('合并差异清单不符 '+k)

def publish(base,decision,head):
    path=base/'module-baselines.json'
    ledger=json.loads(path.read_text()) if path.exists() else {}
    scope=decision['scope']
    track=ledger.setdefault(scope['variant'],{})
    if track.get('commit',scope['baseline']) not in (scope['baseline'],head):
        raise ValueError('模块基准已变化，请重新核对')
    modules=track.setdefault('modules',{})
    seen=set()
    for item in decision['modules']:
        name=item.get('moduleKey') or item['module']
        if name in seen:raise ValueError('同名模块需指定不同的稳定 moduleKey')
        seen.add(name)
        key=item['id']
        accepted=key in decision['approvedUpdates']
        status='依赖未满足' if key in decision.get('blockedUpdates',{}) else decision['decisions'][key]
        previous=modules.get(name,{}).get('selected',scope['baseline'])
        modules[name]=dict(item=item,status=status,selected=head if accepted else previous,
                           candidate=scope['remoteCommit'],accepted=accepted)
    track['commit']=head
    tmp=path.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(ledger,ensure_ascii=False,indent=2)+'\n')
    tmp.replace(path)

def carry(base,out):
    path=base/'module-baselines.json'
    if not path.exists():return
    track=json.loads(path.read_text()).get(out['variant'])
    if not track:
        out['warnings'].append('当前变体没有对应的模块决定记录')
        return
    if track['commit']!=out['baseline']:out['warnings'].append('模块决定与映射基准不一致')
    rows=track['modules']
    out['moduleBaselines']=rows
    out['excludedModules']={k:v for k,v in rows.items() if v['status'] in ('沿用基准','不采纳，另行定义')}
    out['pendingModules']={k:v for k,v in rows.items() if not v['accepted'] and k not in out['excludedModules']}
    if out['pendingModules']:out['warnings'].append('上轮未决模块 '+'、'.join(out['pendingModules']))
