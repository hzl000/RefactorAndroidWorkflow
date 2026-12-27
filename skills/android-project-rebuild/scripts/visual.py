"""Verify evidence, not artistic fidelity. Requires Pillow for image operations."""
from pathlib import Path
import argparse, hashlib, json, subprocess


ROOT = Path('docs/visual-review/local')

def require(ok, message):
    if not ok:
        raise ValueError(message)

def digest(path):
    with Path(path).open('rb') as stream:
        h = hashlib.sha256()
        for block in iter(lambda: stream.read(1048576), b''):
            h.update(block)
        return h.hexdigest()

def read(path):
    return json.loads(Path(path).read_text(encoding='utf8'))

def local(name):
    p = ROOT / name
    require(p.resolve().is_relative_to(ROOT.resolve()) and p.is_file(), '缺少本地证据 '+str(name))
    return p

def pair(design, device):
    from PIL import Image
    a, b = [Image.open(p).convert('RGB') for p in (design, device)]
    require(a.tobytes()!=b.tobytes() or a.size!=b.size, '不能用设计图代替设备图')
    b = b.resize((a.width,round(b.height*a.width/b.width)),Image.Resampling.LANCZOS)
    img = Image.new('RGB',(a.width*2+12,max(a.height,b.height)),'#dddddd')
    img.paste(a); img.paste(b,(a.width+12,0))
    return img

def git(*args):
    return subprocess.check_output(['git',*args]).decode().strip()

def review(record, owner, phase, spec, plan, apk=None):
    from PIL import Image
    require(record['stage']==phase and record['owner']==owner, '错页或错阶段')
    require(record['fingerprint']==spec['fingerprint'] and record['baseline']==plan['baseline'], '设计已变更')
    require(record['reviewer'].strip() and record['reviewer']!=plan['developer'] and record['notes'].strip(), '缺独立验收')
    require(record['result']=='pass' or (record['result']=='accepted' and record.get('userDecision','').strip()),'视觉未通过')
    require(isinstance(record['fixes'],list) and len(record['fixes'])<=3 and all(record['fixes']), '修复记录异常')
    commit=record['commit']
    require(len(commit)==40 and git('rev-parse',commit+'^{commit}')==commit,'无效提交')
    subprocess.run(['git','merge-base','--is-ancestor',commit,'HEAD'],check=True)
    require(spec['sources'] and set(record['sources'])==set(spec['sources']), '源码清单不符')
    for p,blob in record['sources'].items():
        require(git('rev-parse',commit+':'+p)==blob,'来源提交不符 '+p)
        if phase=='live':
            require(git('rev-parse','HEAD:'+p)==blob and git('hash-object',p)==blob,'受影响须复验 '+p)
    paths={k:local(record[k]) for k in ('screen','comparison')}
    paths.update(design=local(spec['design']),tree=local(spec['tree']))
    require(read(paths['tree'])['id']==spec['node'],'节点不符')
    require(all(digest(v)==record['sha'][k] for k,v in paths.items()),'证据变更')
    expected=pair(paths['design'],paths['screen'])
    actual=Image.open(paths['comparison']).convert('RGB')
    require(expected.size==actual.size and expected.tobytes()==actual.tobytes(),'对比图不对应')
    artifact=Path(record['apk'])
    require(artifact.resolve().is_relative_to(Path.cwd().resolve()) and artifact.suffix=='.apk' and artifact.stat().st_size and digest(artifact)==record['sha']['apk'],'APK 不符')
    if apk:
        require(digest(apk)==record['sha']['apk'],'当前包未复验')

def check(owners=(), phase='live', final=False, apk=None, release=None):
    plan=read(local('index.json'))
    mapping=read(plan['mapping'])
    require(plan['baseline']==mapping['验收基准'] and plan['mappingSha']==digest(plan['mapping']), '交接版本不符')
    specs=plan['items']
    require(specs and plan['developer'].strip(),'缺少范围')
    if final:
        require(phase=='live','最终归档必须使用真实验收')
        require(set(mapping['归属节点'])<=set(specs),'全局覆盖不完整')
        owners=list(specs)
    require(owners,'必须指定验收范围')
    seen=set()
    versions={}
    screens={}
    evidence=hashlib.sha256(local('index.json').read_bytes())
    for owner in owners:
        item=specs[owner]
        if owner in mapping['归属节点']:
            require(item['node']==mapping['归属节点'][owner] and item['fingerprint']==mapping['模块版本'][owner], '节点或指纹不符 '+owner)
        elif item.get('variantOf'):
            parent=item['variantOf']
            require(item['variant'].strip() and parent in mapping['归属节点'] and item['fingerprint']==mapping['模块版本'][parent], '子状态来源不符')
        else:
            require(item['supplement'].strip() and owner in Path('docs/visual-review/ai-supplements.md').read_text(),'补齐未登记')
        if item.get('sameAs'):
            require(item['sameAs']!=owner and not specs[item['sameAs']].get('sameAs') and item['reason'].strip(),'重复样本无依据')
            if not final:check([item['sameAs']],phase,apk=apk)
            continue
        for step in (['static'] if phase=='static' else ['static','live']):
            evidence.update(local(item[step]).read_bytes())
            r=read(local(item[step]))
            review(r,owner,step,item,plan,apk if step==phase and not final else None)
            require(r['screen'] not in seen,'重复运行截图')
            seen.add(r['screen'])
            key=(step,r['sha']['screen'])
            require(key not in screens, '多个样式复用了同一设备截图')
            screens[key]=owner
            versions.setdefault(owner,{})[step]=r['sha']['apk']
        if phase=='live':
            require(versions[owner]['static']!=versions[owner]['live'],'静态包不能代替业务包')
    if final:
        f=read(local('final.json'))
        evidence.update(local('final.json').read_bytes())
        require(f['reviewer'].strip() and f['reviewer']!=plan['developer'] and f['notes'].strip() and f['result']=='pass' and f['samples'] and set(f['samples'])<=set(specs),'缺最终独立复核')
        require(f['issues']==[] and f['pendingRechecks']==[] and f['unregisteredSupplements']==[],'仍有未闭环事项')
        require(f['commit']==git('rev-parse','HEAD') and f['indexSha']==digest(local('index.json')) and f['debug']==digest(apk) and f['release']==digest(release),'最终构建或范围变化')
    return evidence.hexdigest()

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['pair','static','live','final'])
    parser.add_argument('items',nargs='*')
    parser.add_argument('--apk')
    parser.add_argument('--release')
    a=parser.parse_args()
    if a.mode=='pair':
        design,screen,out=a.items
        pair(design,screen).save(out,format='PNG')
    else:
        print(check(a.items,'live' if a.mode=='final' else a.mode,a.mode=='final',a.apk,a.release))
