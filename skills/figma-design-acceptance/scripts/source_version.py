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
