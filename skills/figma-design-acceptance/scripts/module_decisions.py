"""Render the reviewed module list and record explicit decisions for one round."""
import argparse
import datetime
import json
import re
from pathlib import Path

OPTIONS = ('采纳','沿用基准','不采纳，另行定义','暂缓','待决定')


def render(folder, choices=()):
    source = json.loads((folder/'source-impact.json').read_text(encoding='utf-8'))
    rows = source['reviewedModules']
    if not rows:
        raise ValueError('请先核对具体影响模块')
    items = {row['id']:row for row in rows}
    if len(items)!=len(rows) or any(not re.fullmatch('V[0-9]{3,}',k) for k in items):
        raise ValueError('模块编号重复或格式错误')
    for key,row in items.items():
        if not all(row.get(k) for k in ('module','change','evidence','verify')):
            raise ValueError('缺少模块复核证据 '+key)
        if not set(row.get('requires',[])) <= items.keys():
            raise ValueError('关联项编号无效 '+key)
    scope = {k:source.get(k) for k in ('baseline','remoteCommit','variant','remote')}
    if not scope['baseline'] or not scope['remoteCommit']:
        raise ValueError('版本尚未核实')
    path = folder/'module-decisions.json'
    record = dict(scope=scope,modules=rows,decisions={k:'待决定' for k in items},history=[])
    if path.exists():
        old = json.loads(path.read_text(encoding='utf-8'))
        if old['scope']!=scope or old['modules']!=rows:
            raise ValueError('版本或范围已变化，请另建复验轮次，保留原记录')
        record['history']=old['history']
        for event in record['history']:
            record['decisions'].update(event['choices'])
    changes = {}
    for pair in choices:
        key,_,value=pair.partition('=')
        if key not in items or key in changes or value not in OPTIONS:
            raise ValueError('无效或重复决定 '+pair)
        changes[key]=value
    if changes:
        record['history'].append(dict(time=datetime.datetime.now().astimezone().isoformat(),choices=changes))
        record['decisions'].update(changes)
    decisions=record['decisions']
    ready={k for k in items if decisions[k]=='采纳'}
    while True:
        keep={k for k in ready if set(items[k].get('requires',[]))<=ready}
        if keep==ready:break
        ready=keep
    record['approvedUpdates']=sorted(ready)
    record['blockedUpdates']={k:sorted(set(row.get('requires',[]))-ready) for k,row in items.items()
                              if decisions[k]=='采纳' and k not in ready}
    lines=['# Skill 4 · 远端更新逐模块决定','',
           f"基准 `{scope['baseline']}` → 候选 `{scope['remoteCommit']}`",'',
           '仅明确采纳且依赖满足的更新可交给 Skill 5。暂缓、待决定或依赖未满足时不引入该更新。','',
           '|编号|模块|变更|前置项|用户决定|','|---|---|---|---|---|']
    def cell(s):return str(s).replace('|','/').replace('\n',' ')
    for k,row in items.items():
        lines.append(f"|{k}|{cell(row['module'])}|{cell(row['change'])}|{', '.join(row.get('requires',[])) or '无'}|{decisions[k]}|")
    lines+=['','## 可交接更新','', '、'.join(sorted(ready)) or '无']
    for k,deps in record['blockedUpdates'].items():
        lines.append(f"- {k} 等待前置项 {'、'.join(deps)}，需决定是否一并采用或另行适配。")
    lines+=['','## 依据与复测范围','']
    for k,row in items.items():
        lines.append(f"- {k} · {row['evidence']} · {row['verify']}")
    lines+=['','## 选择记录','']
    for e in record['history']:
        lines.append('- '+e['time']+' · '+ '，'.join(k+' '+v for k,v in e['choices'].items()))
    if not record['history']:lines.append('尚未选择。')
    path.write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    path.with_suffix('.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    return record


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('--decision',action='append',default=[])
    args=parser.parse_args()
    print(render(args.folder,args.decision)['decisions'])
