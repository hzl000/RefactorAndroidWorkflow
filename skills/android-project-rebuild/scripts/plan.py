"""Write one immutable proposal inside the handoff, never create the new project."""
import argparse, os, re
from pathlib import Path
from preflight import args,inspect,require

def save(h,brief,name,result):
    require(brief.resolve().parent==h and brief.suffix=='.md','规划稿需在交接目录内')
    require(Path(name).name==name and name.startswith('PLAN') and name.endswith('.md'),'计划文件名无效')
    body=brief.read_text(encoding='utf8').strip()
    require(all(re.search(r'^## +'+topic+r'.*?\n\s*(?!#)\S',body,re.M)
                for topic in ('工程与边界','架构与依赖','阶段与验收','风险与决定')),'缺少计划章节或正文')
    stages=[]
    covered=set()
    pending=r'待填|待补充|^占位(?:文字|符|内容)?$|稍后验证|待定|待完善|TODO|TBD|^[-.…]+$'
    goals=set()
    outcomes=set()
    for line in body.splitlines():
        cells=[x.strip() for x in line.strip().strip('|').split('|')]
        stage=cells[0]
        if not re.fullmatch(r'P[0-5](?:-[\w]+)?',stage):
            continue
        require(len(cells)==4 and all(x and not re.search(pending,x,re.I) for x in cells[1:3]),'阶段目标、验收路径或需求列不完整')
        require(stage not in stages,'阶段行重复')
        if stage.startswith('P3'):
            require(stage.startswith('P3-'),'按实际模块拆分 P3')
            goal,expected=(re.sub(r'[\W_\d]+','',x).casefold() for x in cells[1:3])
            require(len(goal)>=4 and len(expected)>=6 and goal!=expected,
                    stage+' 需写明具体功能、操作和可观察结果')
            require(goal not in goals and expected not in outcomes,stage+' 与其他模块描述重复，请分别写明目标与验收')
            goals.add(goal)
            outcomes.add(expected)
        stages.append(stage)
        refs=set(cells[3].split(','))
        if refs=={'-'} and stage in ('P0','P1','P5'):
            continue
        require(refs and refs<=set(result['prds']),'需求引用无效 '+stage)
        covered.update(refs)
    require(list(dict.fromkeys(x[:2] for x in stages))==['P'+str(i) for i in range(6)]
            and [x[:2] for x in stages]==sorted(x[:2] for x in stages),'计划阶段不完整或顺序异常')
    require(covered==set(result['prds']),'有未排期的需求文档')
    rows=[x for x in stages if x.startswith('P3-')]
    if len(rows)==1 and len(result['prds'])>1:
        reason=next((x.split('：',1)[1].strip() for x in body.splitlines()
                     if x.startswith('单模块依据：')),'')
        require(len(re.sub(r'[\W_\d]+','',reason))>=10 and not re.search(pending,reason,re.I),
                '多个需求仅规划一个 P3 模块，需在独立一行说明单模块依据和共同交付原因')
    lines=[body,'','## 本地交接核验 · 待用户确认','',
           '只核对本地交接，不代表实时设计或 APK 验收。未获确认不创建工程。',
           '设计验收 · '+result['verdict'],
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
