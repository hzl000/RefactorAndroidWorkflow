"""Compare the pinned Skill 1 revision with local sources and the upstream tip."""
from collections import defaultdict
from pathlib import Path
import json, os, re, subprocess
from source_version import capture, git

def read(path):
    return json.loads(path.read_text(encoding='utf-8'))

def upstream(root):
    branch=git(root,'symbolic-ref','--short','-q','HEAD',optional=True)
    if not branch:
        raise ValueError('未检出跟踪分支')
    remote=git(root,'config','--get','branch.'+branch+'.remote',optional=True)
    ref=git(root,'config','--get','branch.'+branch+'.merge',optional=True)
    if not remote or remote=='.' or remote.startswith('-') or not ref.startswith('refs/heads/'):
        raise ValueError('未配置远端跟踪分支')
    def remote_git(*args):
        return subprocess.run(['git','-C',str(root),*args],capture_output=True,check=True,
                              env={**os.environ,'GIT_TERMINAL_PROMPT':'0'},timeout=30).stdout
    head=remote_git('ls-remote','--exit-code',remote,ref).split()[0].decode('ascii')
    if not re.fullmatch(r'[a-f0-9]{40,64}',head):
        raise ValueError('远端提交标识异常')
    if git(root,'rev-parse','--verify',head+'^{commit}',optional=True)!=head:
        remote_git('fetch','--no-write-fetch-head','--no-tags','--no-recurse-submodules',
                   '--refmap=',remote,ref)
    return remote+'/'+ref[11:],head

def changes(root,start,end):
    prefix=git(root,'rev-parse','--show-prefix')
    paths=git(root,'diff','--no-ext-diff','--no-renames','--name-only','-z',start,end,
              '--','.',':!docs/analysis/').split('\0')
    return {p[len(prefix):] for p in paths if p}

def callers(root, revision, files):
    """Kotlin/Java lexical candidates only. Do not infer runtime reachability."""
    sources=[f for f in files if f.endswith(('.kt','.java')) and not f.startswith(('docs/','skills/'))]
    result=defaultdict(list)
    if not sources:
        return result
    prefix=git(root,'rev-parse','--show-prefix')
    symbols=defaultdict(set)
    for path in sources:
        if revision:
            code=git(root,'show',revision+':'+prefix+path,optional=True)
        else:
            p=root/path
            if not p.is_file() or p.is_symlink():continue
            code=p.read_text(encoding='utf-8',errors='replace')
        names=re.findall(r'\b(?:class|object|interface)\s+(\w+)|\bfun\s+(?:[\w.<>?]+\.)?(\w+)\s*\(',code)
        for pair in names:
            name=pair[0] or pair[1]
            if len(name)>=5 and name not in ('equals','hashCode','toString','invoke','create'):
                symbols[name].add(path)
    if not symbols:return result
    args=['grep','--no-textconv','-n','-I','-w','-F']
    for sym in symbols:args.extend(['-e',sym])
    if revision:args.append(revision)
    args.extend(['--','*.kt','*.java'])
    proc=subprocess.run(['git','-C',str(root),*args],capture_output=True)
    if proc.returncode not in (0,1):raise ValueError('调用点检索失败')
    rows=proc.stdout.decode('utf-8','replace').splitlines()
    for row in rows:
        if revision:row=row.removeprefix(revision+':')
        match=re.match(r'(.+?\.(?:kt|java)):(\d+):(.*)',row)
        if not match:continue
        path,line,code=match.groups()
        if code.strip().startswith(('import ','//','*')):continue
        for name in sorted(set(re.findall(r'\w+',code)) & symbols.keys()):
            for source in sorted(symbols[name]):
                if path!=source:
                    result[source].append(dict(path=path,line=int(line),symbol=name))
    return result


def impact(root,variant=None):
    root=Path(root).resolve()
    base=root/'docs/analysis'
    actions=read(base/'ACTION_MAP.json')
    ui=read(base/'ui-map.json')
    links={d.get('sourceVersion') or d.get('sourceVersionReview') for d in (actions,ui)}
    links.discard(None)
    if len(links)>1:
        raise ValueError('源码版本记录冲突')
    record={}
    if links:
        p=(base/links.pop()).resolve()
        if not p.is_relative_to(base.resolve()):
            raise ValueError('版本记录超出分析目录')
        record=read(p)
    start=actions.get('commit')
    if not re.fullmatch(r'[a-f0-9]{40,64}',start or '') or ui.get('commit')!=start or record.get('commit',start)!=start:
        raise ValueError('开发侧基准提交缺失或冲突')
    current=capture(root,variant,'acceptance')
    head=current['commit']
    if not head:
        raise ValueError('无法确定当前 Git 提交')
    out=dict(baseline=start,figmaBaselineCommit=actions.get('figmaBaselineCommit',start),baselineStage=record.get('stage'),local=head,branch=current['branch'],
             baselineVariant=record.get('variant'),variant=variant,warnings=[],comparisons={})
    from baseline_ledger import carry
    carry(base,out)
    warnings=out['warnings']
    if not record or record.get('stage')=='review':
        warnings.append('缺少生成时工作区快照，仅能核对基准提交及留存证据')
    if not variant or not record.get('variant') or variant=='unknown':
        warnings.append('构建变体未核实')
    elif variant!=record['variant']:
        warnings.append('构建变体变化，复核对应源码集、依赖和配置')
    before={x['path']:x for x in record.get('changes',[])}
    now={x['path']:x for x in current['changes']}
    local=changes(root,start,head)|{p for p in before.keys()|now.keys() if before.get(p)!=now.get(p)}
    paths={'local':local}
    try:
        name,end=upstream(root)
        diff=changes(root,start,end)
        paths['remote']=diff|{f for f in before if not f.startswith(('skills/','docs/'))}
        left,right=git(root,'rev-list','--left-right','--count',start+'...'+end).split()
        out.update(remote=name,remoteCommit=end,remoteOnly=int(right),baselineOnly=int(left),remoteFiles=len(diff))
    except (subprocess.SubprocessError,OSError,ValueError,IndexError):
        warnings.append('远端版本未核实，请检查跟踪配置、权限或网络')
    # Treat shared definitions and callbacks as many-to-many relations.
    byfile=defaultdict(set)
    owners=defaultdict(set)
    modules=defaultdict(set)
    actions_by_owner=defaultdict(set)
    for row in actions['bindings']:
        owners[row[2]].add(row[0])
        actions_by_owner[row[0]].add(row[2])
    for aid,entry in actions['actions'].items():
        for e in [entry.get('source') or {},*entry.get('evidence',[])]:
            if e.get('path'):byfile[e['path']].add(aid)
    file_modules=defaultdict(set)
    def walk(x,module):
        if isinstance(x,list):
            for v in x:walk(v,module)
        elif isinstance(x,dict):
            if isinstance(x.get('path'),str):file_modules[x['path']].add(module)
            for k,v in x.items():
                if k in actions_by_owner:modules[k].add(module)
                walk(v,module)
    for f in sorted(base.glob('*-map.json')):
        if f.name!='ui-map.json':walk(read(f),f.stem[:-4])
    for aid,scopes in owners.items():
        target=actions['actions'].get(aid,{}).get('target')
        if isinstance(target,str) and target in actions_by_owner:
            for scope in scopes:modules[target].update(modules[scope])
    for name,files in paths.items():
        rows=[]
        calls=callers(root,end if name=='remote' else None,files)
        for f in sorted(files):
            ids=byfile[f]
            scopes={s for aid in ids for s in owners[aid]}
            areas=file_modules[f]|{m for s in scopes for m in modules[s]}
            kind='源码映射' if ids or areas else '辅助文件' if f.startswith(('skills/','docs/')) else '待追溯'
            candidates=set()
            for call in calls[f]:
                path=call['path']
                candidates.update(file_modules[path])
                for aid in byfile[path]:
                    for scope in owners[aid]:candidates.update(modules[scope])
                if not file_modules[path]:candidates.add(Path(path).parent.name)
            rows.append(dict(path=f,kind=kind,modules=sorted(areas),actions=sorted(ids),
                             owners=sorted(scopes),possibleModules=sorted(candidates),references=calls[f]))
        out['comparisons'][name]=rows
    return out

def check(root,variant=None):
    try:
        return impact(Path(root),variant)
    except (OSError,ValueError,KeyError,TypeError,IndexError,subprocess.SubprocessError,RuntimeError):
        return {'warnings':['无法验证源码版本，请核对 Git 历史、Skill 1 记录及映射文件'],'comparisons':{}}
