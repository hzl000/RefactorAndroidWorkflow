import argparse, json, hashlib, os, sys, tempfile, unittest
from pathlib import Path
from zipfile import ZipFile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from archive import archive,git
from preflight import attachments
from plan import save
from review import review

class Workflow(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir,Path.cwd())
        self.root=Path(tmp.name).resolve()
        os.chdir(self.root)

    def test_draft_only(self):
        brief=self.root/'brief.md'
        brief.write_text('P0 P1 P2 P3 P4 P5')
        info=dict(commit='123',rev=3,variant='test',bindings=1,actions=1,components=1,motions=0,prds={},archive=None,selected=[],digest='a',warnings=[])
        with self.assertRaises(ValueError):save(self.root,brief,'PLAN.md',info)
        brief.write_text('\n'.join(f'|P{i}|目标{i}|操作和验收{i}|' for i in range(6)))
        save(self.root,brief,'PLAN.md',info)
        with self.assertRaises(FileExistsError):save(self.root,brief,'PLAN.md',info)
        with self.assertRaises(ValueError):save(self.root,brief,'../PLAN.md',info)
        self.assertEqual(sorted(p.name for p in self.root.iterdir()),['PLAN.md','brief.md'])

    def test_renamed(self):
        a,b=Path('a'),Path('b')
        for p in (a,b):
            p.mkdir()
            (p/'x.kt').write_text('\n'.join(f'val {p.name}{n} = load({n})' for n in range(10)))
            (p/'icon.png').write_bytes(b'test')
        self.assertEqual(len(list(review(a,b))),2)
        (b/'x.kt').write_text('fun unrelated() = 0')
        self.assertEqual(len(list(review(a,b))),1)

    def test_animation(self):
        row={'x':dict(file='animations/x.json',sha256=hashlib.sha256(b'ok').hexdigest())}
        self.assertTrue(attachments(row,None))
        with ZipFile('x.zip','w') as z:z.writestr(row['x']['file'],b'bad')
        with self.assertRaises(ValueError):attachments(row,'x.zip')

    def test_archive(self):
        git('init','-q')
        Path('.gitignore').write_text('delivery/\nbuild/\n')
        git('add','.gitignore')
        git('-c','user.name=Test','-c','user.email=test@example.org','commit','-qm','test')
        git('tag','stage/P3-reader-r1')
        Path('build').mkdir()
        apk=Path('build/test.apk')
        apk.write_bytes(b'fixture')
        a=argparse.Namespace(stage='P3',revision='reader-r1',debug=apk,release=None,mapping=None,version='1',built='fixture')
        self.assertEqual(json.loads(archive(a).read_text())['commit'],git('rev-parse','HEAD'))
        with self.assertRaises(ValueError):archive(a)
        a.stage='P5'
        with self.assertRaises(ValueError):archive(a)
