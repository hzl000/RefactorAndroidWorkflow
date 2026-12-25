from pathlib import Path
import sys,tempfile
sys.path.insert(0,'skills/figma-design-self-check/scripts')
from self_check import save,audit
a=dict(file='A',state=None,errors=[],missing=[],signature=dict(owners=[],actions=[],links=[],motions=[]))
progress=dict(issues=['设备验证',dict(id='S7',level='P2',detail='对齐建议')])
b=dict(a,file='B',locations={},index='0:1',state=dict(a='A',b='B',rev=1,progress=progress))
ev=dict(file='B',rev=1,development=['设备验证'],checks={k:dict(status='通过',evidence='fixture') for k in ['独立导出','多语言与 RTL','通知明暗','字体']})
def check():
    return audit('B','delivery',reader={'A':a,'B':b}.__getitem__,evidence=ev)
with tempfile.TemporaryDirectory() as out:
    r=check()
    assert not save(r,out)[2] and r['sections']['优化建议']==[1]
    progress['issues'].extend([dict(id='X1',level='P0',pending=False,detail='入口缺失'),dict(level='P1',detail='尚缺证据')])
    r=check()
    p,_,failed=save(r,out)
    assert failed and r['sections']=={'必须修改':[2],'待核实':[3],'优化建议':[1]}
    md=p.read_text().split('## 上次')[0]
    for title,label in [('必须修改','入口缺失'),('待核实','尚缺证据'),('优化建议','对齐建议'),('开发待办','设备验证')]:
        assert label in md.split('## '+title)[1].split('## ')[0] and md.count(label)==1
    assert '|S7|' in md and '|X1|' in md
print('report groups passed')
with tempfile.TemporaryDirectory() as out:
    p=save(check(),out)[0]
    index=p.parent.parent/'README.md'
    index.write_text('Personal notes\n'+index.read_text())
    q=save(audit('B','stage',reader={'A':a,'B':b}.__getitem__),out)[0]
    latest=save(check(),out)[0]
    s=index.read_text()
    assert s.startswith('Personal notes') and p.name not in s
    assert 'stage/'+q.name in s and 'delivery/'+latest.name in s
