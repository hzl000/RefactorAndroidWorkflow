import argparse,json,sys,shutil,tempfile,subprocess
from pathlib import Path
sys.path.insert(0,'skills/figma-ai-redesign/scripts')
from workflow_version import files,read,git,run

with tempfile.TemporaryDirectory() as tmp:
    base=Path(tmp)
    remote=base/'remote'
    local=base/'local'
    state=base/'state'
    for skill in Path('skills').iterdir():
        manifest=files(skill)
        manifest.pop('version.json')
        assert manifest==read(skill/'version.json')['files']
        assert (skill/'scripts/workflow_version.py').read_bytes()==Path('skills/figma-ai-redesign/scripts/workflow_version.py').read_bytes()
    root=local/'figma-ai-redesign'
    shutil.copytree(Path('skills')/root.name,root)
    shutil.copytree(root,remote/'skills'/root.name)
    git(remote,'init','-q','-b','main')
    git(remote,'add','.')
    git(remote,'-c','user.email=test@example.com','-c','user.name=test','commit','-qm','release')
    p=root/'version.json'
    p.write_text(json.dumps({**read(p),'version':'1.0.0'}))
    def call(action='check',confirm=False,commit=None,repo=remote,force=False):
        run(argparse.Namespace(action=action,confirm=confirm,commit=commit,force=force),root,state,str(repo))
    def reject(*args):
        try:call(*args)
        except ValueError:return
        raise AssertionError('update should have been blocked')
    call()
    commit=read(state/'check.json')['commit']
    call(repo=base/'offline')
    reject('update',False,commit)
    reject('update',True,'bad')
    extra=root/'local.md'
    extra.write_text('mine')
    reject('update',True,commit)
    assert extra.read_text()=='mine'
    extra.unlink()
    call('update',True,commit)
    assert read(p)['version']==read(remote/'skills'/root.name/'version.json')['version']
    call('rollback',True)
    assert read(p)['version']=='1.0.0'
    try:call(repo=base/'offline')
    except subprocess.CalledProcessError:pass
    assert read(p)['version']=='1.0.0'
    print('version regression passed')
