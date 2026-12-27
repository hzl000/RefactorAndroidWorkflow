"""Write one immutable proposal inside the handoff, never create the new project."""
import argparse, os, re
from pathlib import Path
from preflight import args,inspect,require

def save(h,brief,name,result):
    require(brief.resolve().parent==h and brief.suffix=='.md','规划稿需在交接目录内')
    require(Path(name).name==name and name.startswith('PLAN') and name.endswith('.md'),'计划文件名无效')
    body=brief.read_text(encoding='utf8').strip()
    stages=set()
    for line in body.splitlines():
        cells=[x.strip() for x in line.strip().strip('|').split('|')]
        if len(cells)>=3 and re.fullmatch(r'P[0-5](?:-[\w]+)?',cells[0]):
            require(all(x and x not in ('待填','TODO','…','-') for x in cells[1:3]),'缺少阶段目标或验收路径')
            stages.add(cells[0][:2])
    require(len(stages)==6,'先按模块写全六阶段计划表')
    lines=[body,'','## 本地交接核验 · 待用户确认','',
           '只核对本地交接，不代表实时设计或 APK 验收。未获确认不创建工程。',
           f"源码 `{result['commit']}` · {result['variant']} · B 第 {result['rev']} 版",
           f"功能 {result['actions']} · 绑定 {result['bindings']} · 组件关联 {result['components']} · 动画 {result['motions']}",
           '采纳项 '+('、'.join(result['selected']) or '无'),
           '','|需求文档|绑定数|','|---|---|']
    for rel,count in result['prds'].items():
        p=Path('docs/analysis').resolve()/rel
        lines.append(f'|[{p.stem}]({os.path.relpath(p,h).replace(" ","%20")})|{count}|')
    lines+=['','- 交接摘要 `'+result['digest']+'`','- 动画包摘要 `'+(result['archive'] or '未提供')+'`']
    lines+=['- 需核实 · '+w for w in result['warnings']]
    with (h/name).open('x',encoding='utf8') as f:
        f.write('\n'.join(lines)+'\n')
    return h/name

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    args(parser)
    parser.add_argument('--brief',type=Path,required=True)
    parser.add_argument('--output',default='PLAN.md')
    a=parser.parse_args()
    print(save(a.handoff.resolve(),a.brief,a.output,inspect(a)))
