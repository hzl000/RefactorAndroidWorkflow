import hashlib,io,json,subprocess,sys,tempfile,zipfile
from pathlib import Path
sys.path[:0]=['skills/figma-design-self-check/scripts','skills/figma-ai-redesign/scripts']
from self_check import assign_ids
import check_delivery,delivery
with tempfile.TemporaryDirectory() as folder:
    root=Path(folder)
    report=dict(file='B',issues=[dict(scope='home',detail=s) for s in ('a','b')])
    assign_ids(report,[])
    p=root/'report.json'
    p.write_text(json.dumps(report))
    fresh=dict(file='B',issues=[dict(scope='home',detail=s) for s in ('b','c')])
    assign_ids(fresh,[p])
    assert fresh['issues'][0]['id']==report['issues'][1]['id']
    assert fresh['issues'][1]['id'] not in {i['id'] for i in report['issues']}
    try:assign_ids(dict(file='B',issues=[dict(detail='new',id=report['issues'][0]['id'])]),[p])
    except ValueError:pass
    else:raise AssertionError('reused id')
    script=Path('skills/android-project-analysis/scripts/check_actions.py').resolve()
    (root/'x.kt').write_text('click()')
    binding=[['page','v','x','s']]
    ref=dict(path='x.kt',line=1,symbol='click')
    (root/'action-readback.json').write_text(json.dumps(dict(observed=binding,errors=[],missing=[])))
    for digest,expected in [(None,1),('0'*64,1),(hashlib.sha256(b'click()').hexdigest(),0)]:
        action=dict(source=ref,review='verified')
        if digest:action['evidence']=[dict(ref,end=1,sha256=digest)]
        (root/'ACTION_MAP.json').write_text(json.dumps(dict(actions={'x':action},bindings=binding)))
        r=subprocess.run([sys.executable,str(script),'.'],cwd=root,capture_output=True)
        assert r.returncode==expected,r.stderr
buf=io.BytesIO()
name='animations/ANIM_Test.json'
with zipfile.ZipFile(buf,'w') as z:
    z.writestr(name,json.dumps(dict(w=100,h=100,fr=30,ip=0,op=60,layers=[dict(ty=4,shapes=[])])))
for module in (delivery,check_delivery):
    motions=[dict(id='ANIM_Test',format='json')]
    assert module.verify(motions,buf,{})['pending']
    assert module.verify(motions,buf,{'ANIM_Test':dict(file=name,sha256='0'*64)})['errors']
print('integrity regression passed')
