"""Read only local, approved handoff inputs. No product network or project writes."""
from pathlib import Path
from collections import Counter
from evidence import verify,source_files
from zipfile import ZipFile
import argparse, hashlib, json, shutil, subprocess, sys

SKILLS = Path(__file__).resolve().parents[2]
if not (SKILLS/'android-create-project/SKILL.md').is_file():
    SKILLS = Path.home()/'.agents/skills'

def read(p):
    return json.loads(p.read_text(encoding='utf8'))

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def args(parser):
    parser.add_argument('--handoff', type=Path, required=True)
    parser.add_argument('--archive', type=Path)
    parser.add_argument('--skills',type=Path, default=SKILLS, help='可信的本机技能安装根目录')

def run(cmd):
    return subprocess.run(cmd, check=True, text=True, capture_output=True).stdout.strip()

def attachments(motions, archive, formats=None):
    warnings=[]
    files={}
    for mid,item in motions.items():
        if (formats or {}).get(mid)=='code':
            continue
        if not item.get('file') or not item.get('sha256'):
            require(not item.get('timing'),'文件动画不能用时序替代摘要 '+mid)
            warnings.append(mid+' 交付路径或摘要待核实')
            continue
        require(item['file'] not in files,'动画路径重复')
        files[item['file']]=item['sha256']
    if files and not archive:
        warnings.append('未提供动画 ZIP，开发前核对附件或登记临时复用')
    if archive:
        with ZipFile(archive) as z:
            for name,expected in files.items():
                if name not in z.namelist():
                    warnings.append(name+' 缺失，需登记')
                    continue
                require(z.namelist().count(name)==1 and hashlib.sha256(z.read(name)).hexdigest()==expected,
                        '动画文件重复或内容不符 '+name)
    return warnings

def inspect(a):
    base=Path('docs/analysis').resolve()
    h=a.handoff.resolve()
    require(base in h.parents and 'before-sync' not in h.parts and 'design-acceptance' not in h.relative_to(base).parts,'请指定开发侧当前交接目录')
    m=read(h/'mapping.json')
    proof,verdict=verify(base,h)
    scope=m['验收基准']
    require(all(scope.get(k) for k in ('original','sourceB','file')) and scope.get('rev') is not None,'缺少设计身份')
    # Unchanged projects may carry their source identity only in the Skill 1 maps.
    ui=read(base/'ui-map.json')
    v=m.get('源码版本') or {}
    if not v:
        require(not m.get('确认变更') and ui.get('sourceVersion'),'缺少交接源码版本')
        record=(base/ui['sourceVersion']).resolve()
        require(base in record.parents,'源码记录路径异常')
        data=read(record)
        v=dict(current=data['commit'],variant=data['variant'])
    require(ui['commit']==v['current'],'UI 映射版本不符')
    head=run(['git','rev-parse','HEAD'])
    require(v['current']==head,'本地源码与已接受版本不同，请核对锁定副本，不自动升级')
    actions=read(base/'ACTION_MAP.json')
    require(actions['commit']==head,'事件基准冲突')
    for name in ('android-create-project','android-config-isolation','figma-design-acceptance','android-project-analysis'):
        require((a.skills/name/'SKILL.md').is_file(),'未找到 '+name+'，请核对 --skills')
    for script in ('android-create-project/scripts/create-project.py',
                   'android-config-isolation/scripts/generate-config.py',
                   'android-config-isolation/scripts/install-config.py'):
        require((a.skills/script).is_file(),'初始化工具缺失 '+script)
    checks=[('android-project-analysis','check_actions.py',base),
            ('figma-design-acceptance','handoff.py',h)]
    decisions=h/'module-decisions.json'
    selected=sorted(x['id'] for x in m.get('确认变更',[]))
    if decisions.exists():
        d=read(decisions)
        require(sorted(d['approvedUpdates'])==selected,'采纳项不一致')
        require(all(d['decisions'][i]=='采纳' for i in selected),'未经确认的变更')
    if selected:
        require(decisions.is_file(),'缺少模块决定')
        checks.append(('figma-design-acceptance','sync_baseline.py','verify',h))
    for skill,script,*params in checks:
        try:
            run([sys.executable,'-B',a.skills/skill/'scripts'/script,*params])
        except subprocess.CalledProcessError as e:
            raise ValueError(script+' 核对未通过，先复核对应证据 '+(e.stderr or e.stdout)[-350:]) from e
    rows=m['actions']
    require(rows and {r['action'] for r in rows}==set(actions['actions']),'功能覆盖不完整')
    prds=sorted(p for p in (base/'prd').rglob('*.md') if p.name!='README.md')
    require(prds,'没有功能需求文档')
    files=[*proof,*source_files(base,v,ui,actions,decisions),h/'mapping.json',h/'acceptance-readback.json',base/'ACTION_MAP.json',base/'ui-map.json',*prds]
    files.extend(p for p in (decisions,h/'sync-evidence.json',base/'module-baselines.json',base/'PROJECT_RULES.md') if p.exists())
    expected={}
    if (base/'ANIMATION_MAP.json').exists() or m.get('动画'):
        files.append(base/'ANIMATION_MAP.json')
        expected={x['id']:x['format'] for x in read(files[-1])}
        require(set(expected)==set(m.get('动画',{})),'动画定义与交接不符')
        for mid,fmt in expected.items():
            row=m['动画'][mid]
            if fmt=='code':
                require(row.get('timing'),'代码动画缺少时序 '+mid)
            elif row.get('file'):
                require(row['file']=='animations/'+mid+'.'+fmt,'动画路径不符 '+mid)
    inputs={str(p.relative_to(base)):digest(p) for p in files}
    warnings=attachments(m.get('动画',{}),a.archive,expected)
    if run(['git','status','--porcelain','--','.',':!docs',':!skills']):
        warnings.append('存在本地源码变动，需对照已接受快照再确认')
    config=a.skills/'android-config-isolation'
    interpreter=config/'.venv/bin/python'
    import importlib.util
    if not interpreter.is_file() and importlib.util.find_spec('wonderwords') is None:
        warnings.append('未发现隔离虚拟环境或当前 Python 的 wonderwords 备用依赖，初始化前核对')
    for tool in ('android','adb','java'):
        if not shutil.which(tool):
            warnings.append('未找到 '+tool)
    counts=Counter(r['prd'] for r in rows)
    return dict(verdict=verdict,commit=head,rev=scope['rev'],variant=v.get('variant'),selected=selected,
                actions=len(actions['actions']),bindings=len(rows),components=len(m.get('组件关系',[])),
                motions=len(m.get('动画',{})),archive=digest(a.archive) if a.archive else None,
                prds={str(p.relative_to(base)):counts[str(p.relative_to(base))] for p in prds},
                digest=hashlib.sha256(json.dumps(inputs,sort_keys=True).encode()).hexdigest(),warnings=warnings)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    args(parser)
    print(json.dumps(inspect(parser.parse_args()),ensure_ascii=False,indent=2))
