"""Bind one explicitly selected Skill 4 acceptance round to a handoff. Never edit the report."""
from pathlib import Path
import argparse, hashlib, json, re

def read(p):
    return json.loads(p.read_text(encoding='utf8'))

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def require(ok,msg):
    if not ok:
        raise ValueError(msg)

def evidence(base,h,folder):
    root=(base/'design-acceptance').resolve()
    require(base in root.parents and root in folder.parents and folder!=h,'请选择独立验收轮次')
    m=read(h/'mapping.json')
    scope=m['验收基准']
    require(read(h/'acceptance-readback.json')['scope']==scope,'回读身份不一致')
    reports=[folder/'report.md']
    if (folder/'report-grouped.md').exists():
        reports.append(folder/'report-grouped.md')
    status=set()
    for p in reports:
        text=p.read_text(encoding='utf8')
        line=next((line.strip() for line in text.splitlines() if line.strip() and not line.startswith('#')),'')
        match=re.match(r'^\*\*(有条件通过|通过)(?:\*\*|\s+·)',line)
        require(match and not re.search(r'(?:必须修改|待核实)\s*[：:]?\s*[1-9]',line),'验收未通过或结论不明确 '+p.name)
        status.add(match.group(1))
        require(re.search(r'(?:第\s*'+str(int(scope['rev']))+r'\s*版|\br'+str(int(scope['rev']))+r'\b)',text,re.I),'验收修订不符')
        keys=set(re.findall(r'https://(?:www\.)?figma\.com/(?:design|file)/([\w-]+)',text))
        require(all(scope[k] in keys for k in ('original','sourceB','file')),'验收文件身份不完整')
    require(len(status)==1,'分组报告与正式结论不一致')
    original=read(folder/'mapping.json')
    for key in ('模块版本','组件关系','动画'):
        require(key in original and original[key]==m.get(key),'与验收轮次不符 '+key)
    files=reports+[folder/'mapping.json',h/'acceptance-readback.json']
    if (h/'sync.md').is_file():
        files.append(h/'sync.md')
    require(all(base in f.resolve().parents and not f.is_symlink() for f in files),'证据路径异常')
    return dict(folder=str(folder.relative_to(base)),scope=scope,verdict=status.pop(),
                hashes={str(p.relative_to(base)):digest(p) for p in files})

def verify(base,h):
    path=h/'acceptance-proof.json'
    stored=read(path)
    result=evidence(base,h,(base/stored['folder']).resolve())
    require(stored==result,'验收记录、交接待办或设计身份发生变化，需重新核实')
    return [path]+[base/k for k in result['hashes']],result['verdict']

def source_files(base,v,ui,actions,decision):
    rel=ui['sourceVersion']
    require(actions['sourceVersion']==rel and v.get('record',rel)==rel,'源码版本引用冲突')
    record=(base/rel).resolve()
    require(base in record.parents,'版本记录路径异常')
    d=read(record)
    require(d['commit']==v['current'] and d.get('variant') and d['variant']==v.get('variant'),'构建变体或提交冲突')
    if decision.exists():
        require(read(decision)['scope']['variant']==d['variant'],'模块决定变体冲突')
    return [record,base/'action-readback.json']

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--handoff',type=Path,required=True)
    parser.add_argument('--acceptance',type=Path,required=True)
    args=parser.parse_args()
    base=Path('docs/analysis').resolve()
    h=args.handoff.resolve()
    require((base/'development-handoff') in h.parents and 'before-sync' not in h.parts,'无效交接目录')
    data=evidence(base,h,args.acceptance.resolve())
    with (h/'acceptance-proof.json').open('x',encoding='utf8') as out:
        json.dump(data,out,ensure_ascii=False,indent=2)
        out.write('\n')
    print(data['verdict'])
