import argparse, json, hashlib, os, sys, tempfile, unittest
from pathlib import Path
from zipfile import ZipFile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from archive import archive,git
from unittest.mock import patch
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
        info=dict(commit='123',rev=3,variant='test',bindings=1,actions=1,components=1,motions=0,prds={'prd/a.md':1},verdict='通过',archive=None,selected=[],digest='a',warnings=[])
        with self.assertRaises(ValueError):save(self.root,brief,'PLAN.md',info)
        sections=''.join('## '+x+'\n有效正文\n' for x in ['工程与边界','架构与依赖','阶段与验收','风险与决定'])
        body=sections+'\n'.join(f'|P{i}|目标{i}|操作和验收{i}|prd/a.md|' for i in range(6))
        brief.write_text(body)
        with self.assertRaises(ValueError):save(self.root,brief,'PLAN.md',info)
        body=body.replace('|P3|','|P3-A|')
        brief.write_text(body.replace('目标3','待填写具体内容'))
        with self.assertRaises(ValueError):save(self.root,brief,'PLAN.md',info)
        body=body.replace('目标3|操作和验收3','导出可编辑文件|打开导出文件核对内容')
        brief.write_text(body)
        save(self.root,brief,'PLAN.md',info)
        with self.assertRaises(FileExistsError):save(self.root,brief,'PLAN.md',info)
        with self.assertRaises(ValueError):save(self.root,brief,'../PLAN.md',info)
        self.assertEqual(sorted(p.name for p in self.root.iterdir()),['PLAN.md','brief.md'])

    def test_module_specific_plan(self):
        brief=self.root/'brief.md'
        info=dict(prds={'prd/a.md':1,'prd/b.md':1})
        intro=''.join('## '+x+'\n有效正文\n' for x in ['工程与边界','架构与依赖','阶段与验收','风险与决定'])
        first='|P3-A|导出可编辑文件|重开文件检查文本和页码|prd/a.md,prd/b.md|'
        base=intro+'\n'.join(first if i==3 else f'|P{i}|目标列|验收列|prd/a.md|' for i in range(6))
        for line in ['|P3-A|目标|验收|prd/a.md,prd/b.md|','|P3-A|占位文字|稍后验证|prd/a.md,prd/b.md|',first]:
            for content in (line+'\n'+line.replace('P3-A','P3-B'),line+'\n单模块依据：   '):
                brief.write_text(base.replace(first,content))
                with self.assertRaises(ValueError):save(self.root,brief,'PLAN.md',info)
        self.assertFalse((self.root/'PLAN.md').exists())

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
        a=argparse.Namespace(stage='P3',revision='reader-r1',debug=apk,release=None,mapping=None,version='1.0.0 (1)',built='2026-01-01T00:00:00+08:00')
        with self.assertRaises(ValueError):archive(a)
        with patch('archive.verify_payload'):
            self.assertEqual(json.loads(archive(a).read_text())['commit'],git('rev-parse','HEAD'))
        with self.assertRaises(ValueError):archive(a)
        manifest=json.loads(Path('delivery/P3/reader-r1/manifest.json').read_text())
        self.assertEqual(manifest['apks'],{'debug':'test.apk'})
        self.assertIn('test.apk',manifest['files'])
        a.stage='P5'
        with self.assertRaises(ValueError):archive(a)

        git('tag','stage/P5-reader-r1')
        a.debug=apk.rename('build/app-demo-debug.apk')
        a.release=Path('build/app-demo-release.apk')
        a.release.write_bytes(b'release')
        a.mapping=Path('build/mapping.txt')
        a.mapping.write_text('mapping')
        with patch('apk_check.check',return_value=('demo',['cert'])):
            with self.assertRaisesRegex(ValueError,'index.json'): archive(a)
        a.candidate=True
        with patch('apk_check.check',return_value=('demo',['cert'])) as checked:
            result=archive(a)
            self.assertEqual(json.loads(result.read_text())['visualStatus'],'candidate')
            self.assertEqual([c.args[0].name for c in checked.call_args_list],[a.debug.name,a.release.name])
        for apk in [a.debug,a.release]:
            self.assertEqual((result.parent/apk.name).read_bytes(),apk.read_bytes())
