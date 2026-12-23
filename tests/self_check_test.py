import sys,tempfile,json,copy
sys.path.insert(0,'skills/figma-design-self-check/scripts')
from self_check import audit,save
sig=dict(owners=['STATE_Home'],actions=[json.dumps(['STATE_Home','','ACTION_Test','s1'])],links=[],motions=[])
a=dict(signature=sig,state=None,errors=[],missing=[],index='1:1',locations={'STATE_Home':'1:2'})
b=copy.deepcopy(a)
b['state']=dict(a='A',b='B',rev=1,progress=dict(done=['STATE_Home']))
e=dict(file='B',rev=1,checks={k:dict(status='通过',evidence='fixture') for k in ['独立导出','多语言与 RTL','通知明暗','字体']})
def run(mode='delivery',original=True,ev=e):
    return audit('B',mode,evidence=ev,reader={'B':b,**({'A':a} if original else {})}.__getitem__)
assert not run()['issues']
assert not run(original=False)['compared'] and run(original=False)['issues'][0]['pending']
assert len(run(ev={})['issues'])==4
a['signature']['motions']=b['signature']['motions']=[dict(id='ANIM_Test',format='json')]
assert not run('stage')['issues'] and run()['issues'][0]['scope']=='动画包'
b['missing']=b['signature']['actions']
b['signature']['actions']=[]
assert run()['issues'][0]['level']=='P0'
with tempfile.TemporaryDirectory() as tmp:
    r=run()
    first,_,failed=save(r,tmp)
    second,_,_=save(run(),tmp)
    assert failed and first!=second and '仍存在' in second.read_text(encoding='utf8')
    assert 'node-id=1-2' in first.read_text(encoding='utf8')
print('self-check regression passed')
