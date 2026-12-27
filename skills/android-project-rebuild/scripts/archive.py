"""Archive a verified local build after its local stage tag is created."""
import argparse, hashlib, json, re, shutil, subprocess, tempfile, datetime
from pathlib import Path
from apk_check import metadata,verify_payload

def git(*args):
    return subprocess.check_output(['git',*args],text=True).strip()

def checksum(path):
    with path.open('rb') as f:
        h=hashlib.sha256()
        for block in iter(lambda:f.read(1024*1024),b''):
            h.update(block)
    return h.hexdigest()

def archive(a):
    if not re.fullmatch(r'P[0-5]',a.stage) or not re.fullmatch(r'[\w-]+-r[1-9]\d*',a.revision):
        raise ValueError('使用阶段编号和模块-r序号')
    if a.stage=='P5' and not (a.release and a.mapping):
        raise ValueError('最终交付需要 Release APK 和对应 mapping.txt')
    if bool(a.release)!=bool(a.mapping):
        raise ValueError('Release 及混淆映射必须配套')
    metadata(a.version,a.built)
    tag='stage/'+a.stage+'-'+a.revision
    head=git('rev-parse','HEAD')
    if Path(git('rev-parse','--show-toplevel')).resolve()!=Path.cwd().resolve():
        raise ValueError('请在新工程根目录执行')
    if git('rev-parse','refs/tags/'+tag+'^{commit}')!=head:
        raise ValueError('Tag 与当前交付提交不一致')
    if git('status','--porcelain','--','.',':!docs',':!delivery'):
        raise ValueError('源码有未提交更改，请确认实际构建版本')
    dest=Path('delivery')/a.stage/a.revision
    if dest.exists() or dest.is_symlink() or dest.parent.is_symlink() or Path('delivery').is_symlink():
        raise ValueError('交付路径已存在或指向链接，请检查已有归档')
    apks={'debug':a.debug.name}
    if a.release:
        apks['release']=a.release.name
        if a.debug.name.casefold()==a.release.name.casefold():
            apks={kind:kind+'/'+name for kind,name in apks.items()}
    if any(subprocess.run(['git','check-ignore','-q',str(dest/name)]).returncode for name in apks.values()):
        raise ValueError('先设置 delivery/ 忽略规则')
    data=dict(commit=head,tag=tag,version=a.version,built=a.built,
              archived=datetime.datetime.now().astimezone().isoformat(),files={},apks=apks)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        folder=Path(tmp)/'payload'
        folder.mkdir()
        for kind,path in [('debug',a.debug),('release',a.release),('mapping',a.mapping)]:
            if path is None:
                continue
            name='mapping.txt' if kind=='mapping' else apks[kind]
            if not path.is_file() or not path.stat().st_size or path.suffix!=('.txt' if kind=='mapping' else '.apk'):
                raise ValueError('交付文件缺失或类型错误 '+name)
            (folder/name).parent.mkdir(exist_ok=True)
            shutil.copyfile(path,folder/name)
            data['files'][name]=checksum(folder/name)
            if checksum(path)!=data['files'][name]:
                raise ValueError('复制期间产物变化')
        verify_payload(folder,data)
        scope=getattr(a,'visual',None)
        data['visualStatus']='candidate'
        if a.stage=='P5' and not getattr(a,'candidate',False):
            from visual import check
            data['visualEvidenceSha256']=check(final=True,apk=folder/apks['debug'],release=folder/apks['release'])
            data['visualStatus']='verified'
        elif scope:
            from visual import check
            data['visualEvidenceSha256']=check(scope,apk=folder/apks['debug'])
            data['visualStatus']='sample-verified'
            data['visualScope']=scope
        (folder/'manifest.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
        folder.rename(dest)
    return dest/'manifest.json'

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',help='P0 to P5')
    p.add_argument('revision',help='reader-r1 for tag stage/P3-reader-r1')
    p.add_argument('--version',required=True,help='versionName and versionCode')
    p.add_argument('--built',required=True,help='build timestamp with time zone')
    p.add_argument('--debug',type=Path,required=True)
    p.add_argument('--release',type=Path)
    p.add_argument('--mapping',type=Path)
    p.add_argument('--candidate',action='store_true',help='明确标记未验收候选包')
    p.add_argument('--visual',nargs='+',help='静态和真实样本均通过的归属 ID')
    print(archive(p.parse_args()))
