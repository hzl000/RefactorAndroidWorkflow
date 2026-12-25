"""Archive Skill 1 inputs and verify a reviewed, incremental handoff. Never merge Git."""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
from source_version import git
from baseline_ledger import reviewed,publish
from handoff import verify_handoff


def read(p):
    return json.loads(p.read_text(encoding='utf-8'))


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sync(project, folder, phase):
    base=project/'docs/analysis'
    decision=read(folder/'module-decisions.json')
    scope=decision['scope']
    approved=decision['approvedUpdates']
    items={item['id']:item for item in decision['modules']}
    require(all(k in items and set(items[k].get('requires',[]))<=set(approved) for k in approved),'依赖不完整')
    if phase=='defer':
        require(not approved and not any(v=='采纳' and k not in decision.get('blockedUpdates',{}) for k,v in decision['decisions'].items()),'存在采纳项，需完成同步')
        require(read(base/'ACTION_MAP.json')['commit']==scope['baseline'],'基准已变化')
        publish(base,decision,scope['baseline'])
        return {'deferred':list(items)}
    require(approved and all(decision['decisions'][k]=='采纳' for k in approved),'无有效采纳项')
    head=git(project,'rev-parse','HEAD')
    reviewed(project,folder,decision,head)
    backup=folder/'before-sync'
    if phase=='archive':
        require(not backup.exists(),'旧基准已保存，禁止覆盖')
        sources=[*base.glob('*-map.json'),base/'ACTION_MAP.json',base/'ANIMATION_MAP.json',
                 base/'PROGRESS.md',base/'PROJECT_RULES.md',*sorted((base/'prd').rglob('*.md'))]
        for name in ('ui-map.json','ACTION_MAP.json'):
            require(read(base/name)['commit']==scope['baseline'],'原始提交不匹配')
        sources.extend(folder/name for name in ('mapping.json','mapping.md','module-decisions.json') if (folder/name).exists())
        for src in sources:
            if not src.is_file():continue
            dest=backup/(src.name if src.parent==folder else src.relative_to(base))
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(src,dest)
        return {'archive':str(backup),'baseline':scope['baseline']}
    require(read(backup/'module-decisions.json')==decision,'决定已更新，需重新审核')
    initial=read(backup/'ACTION_MAP.json')
    original=initial.get('figmaBaselineCommit',scope['baseline'])
    mapping=read(base/'ACTION_MAP.json')
    for d in (mapping,read(base/'ui-map.json')):
        require(d['commit']==head and d['figmaBaselineCommit']==original,'映射版本错误')
        record=read(base/d['sourceVersion'])
        require(record['commit']==head and record['variant']==scope['variant'],'构建版本不一致')
    evidence=set()
    for name,row in mapping['actions'].items():
        require(row.get('evidence'),name+' 缺少证据')
        for item in row['evidence']:
            path=item['path']
            lines=(project/path).read_text(encoding='utf-8').splitlines()
            start,end=item['line'],item['end']
            require(1<=start<=end<=len(lines),name+' 源码范围错误')
            digest=hashlib.sha256('\n'.join(lines[start-1:end]).encode()).hexdigest()
            require(digest==item['sha256'],name+' 源码证据失效 '+path)
            evidence.add((path,start,end))
    handoff=read(folder/'mapping.json')
    require(handoff['源码版本']['current']==head,'交接版本错误')
    require(len(handoff['actions'])==len(mapping['bindings']),'交接数量不一致')
    require(sorted(m['id'] for m in handoff['确认变更'])==sorted(approved),'采纳项不一致')
    require({(r['owner'],r['variant'],r['action'],r['slot']) for r in handoff['actions']}==
            {tuple(row[:4]) for row in mapping['bindings']},'交接动作不一致')
    verify_handoff(base,folder,mapping,handoff)
    changes=read(folder/'sync-evidence.json')
    require(set(changes)==set(approved),'缺少模块级复核证据或包含未采纳项')
    for key,entry in changes.items():
        require(entry['sources'] and entry['prds'],'缺少 PRD 或来源 '+key)
        for rel in entry['prds']:
            require(key in (base/rel).read_text(encoding='utf-8'),'缺少 PRD 更新 '+rel)
        for rel,digest in entry['sources'].items():
            require(hashlib.sha256((project/rel).read_bytes()).hexdigest()==digest,'变更文件已漂移 '+rel)
            require(git(project,'hash-object','--',rel)==git(project,'rev-parse',head+':'+rel),'文件与合并提交不符 '+rel)
    if phase=='publish':publish(base,decision,head)
    return dict(commit=head,approved=approved,actions=len(mapping['actions']),evidence=len(evidence),
                bindings=len(mapping['bindings']))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('phase',choices=['archive','verify','publish','defer'])
    p.add_argument('folder',type=Path)
    args=p.parse_args()
    print(sync(Path.cwd(),args.folder,args.phase))
