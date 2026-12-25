import sys,json,tempfile,subprocess,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from source_impact import check

class SourceTest(unittest.TestCase):
    def test_local_remote(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'project'
            root.mkdir()
            def git(*args):
                return subprocess.check_output(['git','-C',str(root),'-c','user.email=test@example.com','-c','user.name=test',*args],text=True).strip()
            git('init','-qb','main')
            f=root/'Shared.kt'
            f.write_text('fun showShared() = 1')
            (root/'Home.kt').write_text('fun home() = showShared()')
            git('add','.')
            git('commit','-qm','initial')
            start=git('rev-parse','HEAD')
            base=root/'docs/analysis'
            base.mkdir(parents=True)
            for name,obj in [('ui-map',{}),('ACTION_MAP',dict(actions={'click':dict(source={'path':'Shared.kt'})},bindings=[['Home','','click']]))]:
                (base/(name+'.json')).write_text(json.dumps(dict(obj,commit=start)))
            (base/'home-map.json').write_text('{"states":{"Home":{}}}')
            self.assertNotIn('remote',check(root)['comparisons'])
            git('remote','add','origin',str(root))
            git('config','branch.main.remote','origin')
            git('config','branch.main.merge','refs/heads/release')
            git('switch','-qc','release')
            f.write_text('fun showShared() = 2')
            git('commit','-qam','update')
            git('switch','-q','main')
            (root/'Extra.kt').write_text('new')
            r=check(root)
            self.assertEqual(r['local'],start)
            self.assertEqual(r['remoteOnly'],1)
            self.assertEqual(r['comparisons']['local'][0]['path'],'Extra.kt')
            entry=r['comparisons']['remote'][0]
            self.assertEqual(entry['modules'],['home'])
            self.assertEqual(entry['actions'],['click'])
            self.assertEqual(entry['references'][0]['path'],'Home.kt')
            self.assertEqual(f.read_text(),'fun showShared() = 1')
