from pathlib import Path
import sys,subprocess,tempfile
sys.path.insert(0,'skills/android-project-analysis/scripts')
from source_version import record
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    def git(*args):
        return subprocess.check_output(['git','-C',tmp,*args],text=True).strip()
    def snap():
        return record(root,'demoDebug','start')[1]
    assert snap()['git']=='no_repository'
    git('init','-q','-b','main')
    assert snap()['git']=='unborn'
    f=root/'Hello 世界.kt'
    f.write_text('v1')
    git('add',f.name)
    git('-c','user.name=test','-c','user.email=test@example.org','commit','-qm','first')
    git('tag','v1')
    s=snap()
    assert not s['changes'] and s['tags']==['v1'] and s['branch']=='main'
    assert not snap()['changedFields']
    git('switch','-q','--detach')
    assert snap()['branch']=='detached HEAD'
    f.write_text('v2')
    git('add',f.name)
    f.write_text('v3')
    (root/'new.kt').write_text('new')
    (root/'docs/analysis/ui-map.json').write_text('{"commit":"old"}')
    s=snap()
    assert {x['status'] for x in s['changes']}=={'MM','??'}
    assert s['mismatches']==['ui-map.json']
    f.write_text('v4')
    assert 'changes' in snap()['changedFields']
    assert git('show',':'+f.name)=='v2'
print('source version tests passed')
