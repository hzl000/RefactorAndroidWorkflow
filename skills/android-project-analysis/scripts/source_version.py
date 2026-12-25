"""Capture a developer-only Git baseline without modifying the index or source."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess


def git(root, *args, optional=False):
    r = subprocess.run(['git', '--no-optional-locks', '-C', str(root), *args],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode:
        if optional and r.returncode in (1, 128):
            return ''
        raise RuntimeError('Git 读取失败，请检查工作区权限与仓库状态')
    return os.fsdecode(r.stdout).rstrip('\n')


def fingerprint(path):
    if path.is_symlink():
        return hashlib.sha256(os.fsencode(os.readlink(path))).hexdigest()
    if not path.is_file():
        return None
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def capture(root, variant, stage):
    data = dict(stage=stage, recordedAt=datetime.datetime.now().astimezone().isoformat(),
                variant=variant, commit=None, branch=None, changes=[], git='unknown')
    try:
        if git(root,'rev-parse','--is-inside-work-tree',optional=True)!='true':
            data['git']='no_repository'
            return data
        head=git(root,'rev-parse','--verify','HEAD',optional=True)
        branch=git(root,'symbolic-ref','--short','-q','HEAD',optional=True)
        data.update(git='tracked' if head else 'unborn',commit=head or None,
                    branch=branch or 'detached HEAD',
                    commitTime=git(root,'log','-1','--format=%cI',head) if head else None,
                    tags=git(root,'tag','--points-at',head).splitlines() if head else [])
        prefix=git(root,'rev-parse','--show-prefix')
        rows=git(root,'status','--porcelain=v1','-z','--no-renames','-uall',
                 '--ignore-submodules=none','--','.',':!docs/analysis/').split('\0')
        for row in filter(None,rows):
            name=row[3:]
            if not name.startswith(prefix):
                raise RuntimeError('Git 路径超出项目范围')
            name=name[len(prefix):]
            path=root/name
            item=dict(path=name,status=row[:2],sha256=fingerprint(path))
            if path.is_dir() and not path.is_symlink():
                item['submoduleHead']=git(path,'rev-parse','HEAD',optional=True)
            data['changes'].append(item)
        data['indexTreeChanges']=hashlib.sha256(subprocess.check_output(
            ['git','--no-optional-locks','-C',str(root),'diff','--cached','--raw',
             '--no-abbrev','--no-renames','-z','--','.',':!docs/analysis/'])).hexdigest()
        if head!=git(root,'rev-parse','--verify','HEAD',optional=True):
            raise RuntimeError('采集期间提交变化，请重新采集')
    except FileNotFoundError:
        data['git']='git_unavailable'
    return data


def record(root, variant, stage):
    data=capture(root,variant,stage)
    out=root/'docs/analysis'
    refs={}
    for name in ('ui-map.json','ACTION_MAP.json'):
        p=out/name
        if p.is_file():
            refs[name]=json.loads(p.read_text(encoding='utf-8')).get('commit')
    data['mappingCommits']=refs
    data['mismatches']=[k for k,v in refs.items() if not data['commit'] or v!=data['commit']]
    folder=out/'source-versions'
    folder.mkdir(parents=True,exist_ok=True)
    previous=sorted(folder.glob('*.json'))
    if previous:
        last=json.loads(previous[-1].read_text(encoding='utf-8'))
        data['previous']=previous[-1].name
        data['changedFields']=[k for k in ('git','commit','branch','variant','changes','indexTreeChanges')
                               if last.get(k)!=data.get(k)]
    stem=datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'-'+stage
    p=folder/(stem+'.json')
    p.write_text(json.dumps(data,ensure_ascii=True,indent=2)+'\n',encoding='utf-8')
    lines=['# Android 源码版本记录','',f"采集时间 {data['recordedAt']} · 阶段 {stage}",
           f"构建变体 `{variant}` · Git 状态 {data['git']}",
           f"分支 `{data['branch'] or '未知'}` · 提交 `{data['commit'] or '无可验证提交'}`",
           f"提交时间 {data.get('commitTime') or '未知'} · 标签 {', '.join(data.get('tags',[])) or '无'}",
           f"项目范围内变更 {len(data['changes'])} 项，排除 docs/analysis、Git 忽略项及项目外文件。",
           '映射提交不一致项 '+('、'.join(data['mismatches']) or '无')+'。已检查 '+('、'.join(refs) or '暂无映射文件'),
           '与上次相比有变化的字段 '+('、'.join(data.get('changedFields',[])) or ('无' if previous else '首次采集')),
           '',f'[完整记录]({p.name})','',
           '状态码采用 Git 短格式，首列为暂存区，次列为工作区，?? 为未跟踪。摘要用于检测变化，不能恢复未提交内容。','']
    for title,aux in [('项目文件',False),('文档与工作流文件',True)]:
        items=[i for i in data['changes'] if i['path'].startswith(('docs/','skills/'))==aux]
        lines.append(f'## {title}变更（{len(items)}）')
        lines.extend('- `'+i['status']+'` '+json.dumps(i['path'],ensure_ascii=False) for i in items)
    p.with_suffix('.md').write_text('\n\n'.join(lines)+'\n',encoding='utf-8',errors='backslashreplace')
    return p,data


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--variant',required=True)
    parser.add_argument('--stage',required=True,choices=['start','resume','delivery','review'])
    args=parser.parse_args()
    path,data=record(Path.cwd(),args.variant,args.stage)
    print(path)
    print(data['git'],data['branch'],data['commit'],len(data['changes']),data['mismatches'],data.get('changedFields'))
