"""Read-only design audit. All output goes to the local report directory."""
import argparse,datetime,json,re,sys
from pathlib import Path
from collections import Counter
from urllib.parse import quote
from client import file,snapshot
from delivery import verify

def clean(text):
    return str(text).replace('|','/').replace('\n',' ').replace('<','&lt;').replace('>','&gt;')

def classify(report):
    groups = {name: [] for name in ('必须修改', '待核实', '优化建议')}
    for number, item in enumerate(report['issues'], 1):
        category = '待核实' if item['pending'] else '优化建议' if item['level']=='P2' else '必须修改'
        item['category'] = category
        item['blocking'] = item['level'] in ('P0','P1')
        groups[category].append(number)
    report['sections'] = groups
    return report


def audit(key,mode,archive=None,evidence=None,reader=snapshot):
    issues=[]
    def add(level,scope,detail,fix,pending=False,node=None):
        issues.append(dict(level=level,scope=scope,detail=detail,fix=fix,pending=pending,node=node))
    report=dict(file=key,mode=mode,issues=issues,coverage=[],todo=[],compared=False)
    try:
        b=reader(key)
        state=b['state']
        if not state or state['b']!=key or state['a']==key:raise ValueError('需要已初始化的 B 链接')
        sig=b['signature']
    except Exception as exc:
        add('P0','B','无法核验副本：'+str(exc)[:240],'检查链接、当前 Figma 通道、权限与 INDEX 后重试',True)
        return classify(report)
    progress=state.get('progress') or {}
    locations=b['locations']
    report.update(index=b['index'],locations=locations,rev=state['rev'],original=state['a'])
    for err in b['errors']:
        row=err if isinstance(err,list) else [err]
        add('P0','映射',str(err),'按 A 及冻结基准复核，确认后交给 Skill 2 修复',node=row[1] if len(row)>1 and re.fullmatch(r'[I0-9:;]+',str(row[1])) else None)
    for raw in b['missing']:
        owner,variant,action,slot=json.loads(raw)
        add('P0',owner,f'缺少 {action} {variant} {slot}','恢复该状态下的功能入口及绑定')
        issues[-1].update(rule='missing-binding',action=action,variant=variant,slot=slot)
    try:
        a=reader(state['a'])
    except Exception as exc:
        add('P0','原稿','原稿不可访问，无法完成 A 对照：'+str(exc)[:170],'检查 A 权限和连接，保留 B 冻结基准检查结果',True)
    else:
        if a['state'] or a['errors'] or a['missing']:
            add('P0','原稿','A 身份或基准异常','请开发侧确认原始基准',True)
        else:
            report['compared']=True
            for field,label in [('owners','状态或共享定义'),('links','组件关系'),('actions','功能绑定'),('motions','动画定义')]:
                def bag(x):
                    return Counter(json.dumps(i,sort_keys=True,ensure_ascii=False) if isinstance(i,dict) else i for i in x[field])
                left,right=bag(a['signature']),bag(sig)
                for counts,kind in [(left-right,'缺失'),(right-left,'新增')]:
                    for item,n in counts.items():
                        if field=='actions' and kind=='缺失' and item in b['missing']:continue
                        v=item if field=='owners' else json.loads(item)
                        scope=v if field=='owners' else v['id'] if field=='motions' else v[0]
                        add('P0',scope or label,f'{label}{kind} ×{n} {item}','核对归属、引用与原始定义')
    owners=set(sig['owners'])
    done=set(progress.get('done',[]))
    delivery=mode=='delivery'
    report['todo']=sorted(owners-done)
    report['coverage']=[f"归属 {len(owners)}，功能绑定 {len(sig['actions'])}，组件引用 {len(sig['links'])}，动画定义 {len(sig['motions'])}，已登记完成 {len(done & owners)}"]
    if done-owners:add('P0','进度','存在未知归属 '+str(sorted(done-owners)),'核对进度与节点')
    if delivery and report['todo']:
        add('P1','进度',f"尚有 {len(report['todo'])} 项未登记完成，见清单",'核对实际完成范围，补齐设计或更新进度',True)
    evidence=evidence or {}
    if evidence and (evidence.get('file')!=key or evidence.get('rev')!=state['rev']):
        add('P1','证据','检查记录文件或版本不符','按当前 B 重新核对',True)
        evidence={}
    development = evidence.get('development', [])
    report['development'] = list(development) if isinstance(development,list) else []
    for item in progress.get('development',[]) or []:
        if isinstance(item,str) and item not in report['development']:
            report['development'].append(item)
    for item in progress.get('issues',[]):
        item=item if isinstance(item,dict) else {'detail':item}
        if item.get('status')=='resolved':continue
        detail=str(item.get('detail',item))
        if detail in report['development'] and 'level' not in item and not item.get('scope'):
            continue
        level='P2' if item.get('type')=='font' else item.get('level','P1')
        pending=item.get('pending',level!='P2') is not False
        fix=item.get('fix') or ('可选优化' if level=='P2' else '核对原始记录与节点')
        add(level if level in ('P0','P1','P2') else 'P1',item.get('scope','遗留问题'),detail,fix,pending,item.get('node'))
        issues[-1].update({k:item[k] for k in ('id','rule','action','variant','slot') if k in item})
    for m in sig['motions']:
        if m['format']=='code' and delivery and not str(evidence.get('notes',{}).get(m['id'],'')).strip():
            add('P1',m['id'],'代码动效说明待核实','核对时序、关键帧及参数并注明位置',True)
    needs=any(m['format']!='code' for m in sig['motions'])
    if archive:
        try:
            result=verify(sig['motions'],archive,progress.get('animations') or {})
            report['coverage'].append(f"动画文件格式通过 {len(result['files'])} 件")
            report['coverage'].append(f"交付摘要匹配 {len(result['files'])-len(result['pending'])-sum(Path(n).stem in result['files'] for n,_ in result['errors'])} 件")
            for path,msg in result['pending']:
                add('P1',Path(path).stem,msg,'核对原始交付清单后补登记摘要',True)
            for path,msg in result['errors']:
                add('P1',Path(path).stem,path+' '+msg,'按动画 ID 补交正确文件')
        except Exception as exc:add('P1','动画包',str(exc),'核对 ZIP 和读取环境',True)
    elif needs and delivery:add('P1','动画包','未提供动画资源包','提交独立 ZIP，根目录包含 animations/')
    elif needs:report['coverage'].append('阶段自检未检查动画包，交付时需补验')
    report['coverage'].append('范围 · '+('全稿' if delivery else str(evidence.get('scope') or '已登记完成的归属')))
    checks=evidence.get('checks',{})
    for name in ['独立导出','多语言与 RTL','通知明暗','字体']:
        entry=checks.get(name,{})
        grade='P2' if name=='字体' else 'P1'
        detail=str(entry.get('evidence','')).strip()
        status=entry.get('status')
        if status in ('通过','不适用') and detail:
            report['coverage'].append(f'{name} · {status} · {detail}')
        else:
            add(grade,name,detail or '缺少可核实的检查记录','系统字体回退，记录待补文件' if grade=='P2' else '按本次范围补验并记录节点和依据',status!='未通过')
            issues[-1]['rule']='check:'+name
    for i in evidence.get('findings',[]):
        if i['level'] not in ('P0','P1','P2'):raise ValueError('未知级别')
        add(i['level'],i['scope'],i['detail'],i['fix'],i.get('pending',False),i.get('node'))
        issues[-1].update({k:i[k] for k in ('id','rule','action','variant','slot') if k in i})
    return classify(report)

def issue_key(item):
    # Prefer a stable rule supplied by the inspector over free-form evidence.
    return json.dumps([item.get(k) or '' for k in ('scope','action','variant','slot')]+
                      [item.get('rule') or item['detail'],'' if item.get('action') else item.get('node') or ''],ensure_ascii=False)


def assign_ids(report, history):
    registry={}
    reserved={}
    for path in sorted(history):
        doc=json.loads(path.read_text(encoding='utf8'))
        if doc.get('file')!=report['file']:continue
        for issue in doc.get('issues',[]):
            key=issue_key(issue)
            if issue.get('id'):
                label=str(issue['id'])
                if reserved.setdefault(label,key)==key:
                    registry.setdefault(key,label)
    seen=set()
    for issue in report['issues']:
        key=issue_key(issue)
        if key in seen:
            raise ValueError('重复问题，请合并或提供不同的 rule、action 或 slot')
        seen.add(key)
        if key in registry:continue
        if issue.get('id'):
            label=str(issue['id'])
            if label in reserved:raise ValueError('问题编号冲突 '+label)
            reserved[label]=key
            registry[key]=label
    n=1
    for key in sorted(seen-set(registry)):
        while f'S{n:03d}' in reserved:n+=1
        registry[key]=f'S{n:03d}'
        n+=1
    for issue in report['issues']:
        issue['id']=registry[issue_key(issue)]


def save(r,folder):
    now=datetime.datetime.now().astimezone()
    folder=Path(folder)/r['file']/r['mode']
    folder.mkdir(parents=True,exist_ok=True)
    prior=sorted(folder.glob('*.json'))
    name=now.strftime('%Y%m%d-%H%M%S-%f')
    r['time']=now.isoformat()
    assign_ids(r,folder.parent.glob('*/*.json'))
    issues=classify(r)['issues']
    counts=Counter(i['level'] for i in issues)
    verdict='未通过' if counts['P0']+counts['P1'] else '交付自检通过' if r['mode']=='delivery' else '阶段检查通过（未做交付验收）'
    summary=f"{verdict} · P0 {counts['P0']} · P1 {counts['P1']} · P2 {counts['P2']} · 其中待核实 {sum(bool(i['pending']) for i in issues)}"
    summary += ' · ' + ' · '.join(f'{k} {len(v)}' for k,v in r['sections'].items())
    r['summary']=summary
    def link(label,node=None):
        path='https://www.figma.com/design/'+r['file']+'/'
        if node:path+='?node-id='+quote(str(node).replace(':','-'))
        return '['+clean(label).replace(']','）')+']('+path+')'
    mode='交付自检' if r['mode']=='delivery' else '阶段自检'
    lines=['# Skill 3 figma-design-self-check · '+mode,'',summary,'',
           r['time']+' · '+link('打开 B')+' · 进度版本 '+str(r.get('rev','未知')),'',
           '已对照原稿 A' if r['compared'] else '有限检查，未完成原稿 A 对照','']
    if r.get('original') and re.fullmatch(r'[A-Za-z0-9_-]+',r['original']):
        lines.extend(['[B 关联的 A](https://www.figma.com/design/'+r['original']+'/)。通过 .fig 交付时，此链接指向设计侧导入稿。',''])
    token=issue_key
    labels = [('必须修改','影响验收','整改要求'), ('待核实','先补证据，无需直接改稿','核实方法'),
              ('优化建议','可选，不影响验收','可选做法')]
    for group,note,action in labels:
        lines+=['',f'## {group}（{note}）','']
        numbers=r['sections'][group]
        if not numbers:
            lines.append('无')
            continue
        lines.extend([f'|编号|等级|阻塞验收|模块或节点|依据|{action}|','|---|---|---|---|---|---|'])
        for j in numbers:
            i=issues[j-1]
            target=i.get('node') or r.get('locations',{}).get(i['scope']) or r.get('index')
            block='是' if i['blocking'] else '否'
            lines.append(f"|{clean(i.get('id',j))}|{i['level']}|{block}|{link(i['scope'],target)}|{clean(i['detail'])}|{clean(i['fix'])}|")
    if r.get('development'):
        lines+=['','## 开发待办','']+['- '+clean(x) for x in r['development']]
    lines+=['','## 检查范围与证据','']
    lines.extend(clean(x)+'  ' for x in r['coverage'])
    if prior:
        lines+=['','## 上次同模式问题复查','',prior[-1].stem+'  ']
        old=json.loads(prior[-1].read_text(encoding='utf8'))
        keys={token(i) for i in issues}
        for i in old['issues']:
            status='仍存在' if token(i) in keys else '转开发验证' if i['detail'] in r.get('development',[]) else '本次未检出，需核实覆盖范围后确认修复'
            lines.append('- '+clean(i.get('id','历史'))+' · '+clean(i['scope'])+' · '+clean(i['detail'])+' · '+status)
    if r['todo']:
        lines+=['','## 未登记完成的归属','']
        lines.extend('- '+link(s,r['locations'][s]) for s in r['todo'])
    lines+=['','仅检查功能映射、交付条件与所附证据。视觉效果由产品验收。请设计师确认问题编号后再交给 Skill 2 figma-ai-redesign，报告本身不授权修改。']
    path=folder/(name+'.md')
    path.write_text('\n'.join(lines)+'\n',encoding='utf8')
    (folder/(name+'.json')).write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8')
    # Keep stage and delivery separate, including failed reports.
    index=folder.parent/'README.md'
    marker='<!-- design-self-check -->'
    old=index.read_text(encoding='utf8') if index.exists() else ''
    links=['## 当前自检报告','', '交付前看交付自检。阶段自检只覆盖当次范围。','']
    for mode,title in [('delivery','交付自检'),('stage','阶段自检')]:
        reports=sorted((folder.parent/mode).glob('*.md'))
        if reports:
            latest=reports[-1]
            links.append(f'- [{title}]({mode}/{latest.name})')
    text=marker+'\n'+'\n'.join(links)+'\n'+marker
    parts=old.split(marker)
    if len(parts)==3:
        content=parts[0]+text+parts[2]
    elif len(parts)==1:
        content=(old.rstrip()+'\n\n' if old else '')+text+'\n'
    else:
        raise ValueError('自检导航标记不完整，请保留原报告并核对 README.md')
    index.write_text(content,encoding='utf8')
    return path,summary,bool(counts['P0']+counts['P1'])

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('link')
    p.add_argument('--mode',choices=['stage','delivery'],default='delivery')
    p.add_argument('--archive',type=Path)
    p.add_argument('--evidence',type=Path)
    p.add_argument('--out',type=Path,default=Path.home()/'FigmaChecks')
    p.add_argument('--inventory',action='store_true')
    args=p.parse_args()
    key=file(args.link)
    if not key or not re.fullmatch('[A-Za-z0-9_-]+',key):p.error('请提供 Figma B 链接')
    if args.inventory:
        doc=snapshot(key)
        if not doc['state']:p.error('请提供已初始化的 B')
        print(json.dumps(dict(file=key,rev=doc['state']['rev'],locations=doc['locations'],progress=doc['state']['progress'],motions=doc['signature']['motions']),ensure_ascii=False))
        sys.exit(0)
    evidence=json.loads(args.evidence.read_text(encoding='utf8')) if args.evidence else None
    report=audit(key,args.mode,args.archive,evidence)
    path,summary,failed=save(report,args.out)
    print(summary)
    print(path)
    sys.exit(1 if failed else 0)
