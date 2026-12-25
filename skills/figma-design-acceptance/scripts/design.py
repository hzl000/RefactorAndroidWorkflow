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


def audit(key,mode,archive=None,evidence=None,reader=snapshot, imported=False, *, original=None):
    issues=[]
    def add(level,scope,detail,fix,pending=False,node=None):
        issues.append(dict(level=level,scope=scope,detail=detail,fix=fix,pending=pending,node=node))
    report=dict(file=key,mode=mode,original=original,issues=issues,coverage=[],todo=[],compared=False)
    try:
        b=reader(key)
        report['channels']={'B':b.get('channel')}
        state=b['state']
        if b['file']!=key or not state or (not imported and state['b']!=key) or state['a'] in (key,state['b']):raise ValueError('需要已初始化的 B 链接')
        sig=b['signature']
    except Exception as exc:
        add('P0','B','无法核验副本：'+str(exc)[:240],'检查链接、Figma 通道、权限与 INDEX 后重试',True)
        return classify(report)
    progress=state.get('progress') or {}
    locations=b['locations']
    report.update(sourceB=state['b'], versions=b.get('versions',{}), index=b['index'],locations=locations,rev=state['rev'],designA=state['a'])
    for err in b['errors']:
        row=err if isinstance(err,list) else [err]
        add('P0','映射',str(err),'按 A 及冻结基准复核，确认后交给 Skill 2 修复',node=row[1] if len(row)>1 and re.fullmatch(r'[I0-9:;]+',str(row[1])) else None)
    for raw in b['missing']:
        owner,variant,action,slot=json.loads(raw)
        add('P0',owner,f'缺少 {action} {variant} {slot}','恢复该状态下的功能入口及绑定')
    try:
        if not original:
            raise ValueError('未提供开发侧原始 A，请从项目交付记录定位')
        if original in (key, state['b']):
            raise ValueError('开发侧 A 与 B 文件身份冲突')
        a=reader(original)
        report['channels']['A']=a.get('channel')
    except Exception as exc:
        add('P0','原稿','未完成开发侧原始 A 对照：'+str(exc)[:170],'核实开发侧原稿链接、权限和连接，保留 B 冻结基准检查结果',True)
    else:
        if a.get('file')!=original or a['state'] or a['errors'] or a['missing']:
            add('P0','原稿','A 身份或基准异常','请开发侧确认原始基准',True)
        else:
            report['compared']=True
            report['originalLocations']=a['locations']
            for field,label in [('owners','状态或共享定义'),('links','组件关系'),('actions','功能绑定'),('motions','动画定义')]:
                def bag(x):
                    if field=='links':
                        # Local component IDs may change on import. Compare all
                        # referring scopes per master to catch detached copies.
                        groups={}
                        for raw in x[field]:
                            scope,parent,name,remote,node=json.loads(raw)
                            groups.setdefault((parent,name,remote,node),[]).append(scope)
                        return Counter(json.dumps([sorted(scopes),parent,name,remote],ensure_ascii=False)
                                       for (parent,name,remote,_),scopes in groups.items())
                    return Counter(json.dumps(i,sort_keys=True,ensure_ascii=False) if isinstance(i,dict) else i for i in x[field])
                left,right=bag(a['signature']),bag(sig)
                for counts,kind in [(left-right,'缺失'),(right-left,'新增')]:
                    for item,n in counts.items():
                        if field=='actions' and kind=='缺失' and item in b['missing']:continue
                        v=item if field=='owners' else json.loads(item)
                        scope=v if field=='owners' else v['id'] if field=='motions' else (v[0][0] or v[1]) if field=='links' else v[0]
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
    if evidence and (evidence.get('file')!=key or evidence.get('rev')!=state['rev'] or evidence.get('scope')!='delivery'):
        add('P1','证据','检查记录文件、版本或范围不符','按当前 B 重新核对',True)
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
        if item.get('id'):issues[-1]['id']=item['id']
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
    for i in evidence.get('findings',[]):
        if i['level'] not in ('P0','P1','P2'):raise ValueError('未知级别')
        add(i['level'],i['scope'],i['detail'],i['fix'],i.get('pending',False),i.get('node'))
        if item_id:=i.get('id'):issues[-1]['id']=item_id
    return classify(report)



if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='只读检查当前 Figma B 交付稿')
    parser.add_argument('link')
    parser.add_argument('--imported-fig', action='store_true')
    parser.add_argument('--original',help='开发侧项目记录中的原始 Figma A 链接')
    parser.add_argument('--archive', type=Path)
    parser.add_argument('--evidence',type=Path,help='本轮开发侧核查证据 JSON')
    parser.add_argument('--readback',type=Path,help='输出独立绑定定位记录，供同步复核')
    parser.add_argument('--project',type=Path,default=Path.cwd())
    parser.add_argument('--variant',help='本轮实际核对的构建变体')
    args = parser.parse_args()
    key = file(args.link)
    if not key:
        parser.error('需要当前 B 文件的 Figma 链接')
    evidence=json.loads(args.evidence.read_text(encoding='utf-8')) if args.evidence else {}
    snapshots={}
    def read_current(k):
        snapshots[k]=snapshot(k)
        return snapshots[k]
    result = audit(key, 'delivery', args.archive, evidence=evidence,reader=read_current,
                   imported=args.imported_fig, original=file(args.original) if args.original else None)
    if args.readback:
        from handoff import save_readback
        save_readback(args.readback,result,snapshots)
    from source_impact import check
    impact=check(args.project,args.variant)
    result['sourceImpact']=impact
    affected=[row for rows in impact['comparisons'].values() for row in rows if row['kind']!='辅助文件']
    if affected or impact['warnings']:
        result['issues'].append(dict(level='P1',scope='开发侧源码版本',pending=True,node=None,
            detail='；'.join(impact['warnings']+[f'需核对 {len(affected)} 条非辅助文件变化记录']),
            fix='开发侧逐模块核实并确认采用版本，不自动交给设计师'))
        classify(result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
