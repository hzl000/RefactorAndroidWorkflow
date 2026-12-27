import json, os, sys, tempfile, unittest, subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import visual as v
try:
    from PIL import Image
except ImportError:
    Image=None

@unittest.skipUnless(Image, '需 Pillow 运行视觉验收测试')
class Evidence(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir,Path.cwd())
        os.chdir(tmp.name)
        root=v.ROOT
        root.mkdir(parents=True)
        Path('View.kt').write_text('view')
        v.git('init','-q')
        v.git('add','View.kt')
        v.git('-c','user.name=Test','-c','user.email=t@example.invalid','commit','-qm','test')
        self.commit=v.git('rev-parse','HEAD')
        def write(p,obj):p.write_text(json.dumps(obj))
        self.write=write
        write(Path('map.json'),{'验收基准':{'rev':1},'归属节点':{'home':'1'},'模块版本':{'home':'abc'}})
        write(root/'tree',dict(id='1'))
        Image.new('RGB',(6,8),'red').save(root/'design.png')
        spec=dict(node='1',fingerprint='abc',sources=['View.kt'],tree='tree',design='design.png',static='static',live='live')
        self.plan=dict(mapping='map.json',mappingSha=v.digest('map.json'),baseline={'rev':1},developer='dev',items={'home':spec})
        write(root/'index.json',self.plan)
        for phase in ['static','live']:
            apk=Path(phase+'.apk')
            apk.write_bytes(phase.encode())
            sc=phase+'.png'
            pic=phase+'Pair.png'
            Image.new('RGB',(9,12),'blue').save(root/sc)
            v.pair(root/'design.png',root/sc).save(root/pic)
            hashes={k:v.digest(root/x) for k,x in dict(design='design.png',tree='tree',screen=sc,comparison=pic).items()}
            write(root/phase,dict(owner='home',stage=phase,commit=self.commit,baseline={'rev':1},reviewer='review',result='pass',notes='OK',fixes=[],fingerprint='abc',apk=str(apk),screen=sc,comparison=pic,sources={'View.kt':v.git('rev-parse','HEAD:View.kt')},sha=dict(hashes,apk=v.digest(apk))))
    def test_gate(self):
        self.assertTrue(v.check(['home'],apk='live.apk'))
        with self.assertRaises(ValueError):v.check(['home'],apk='static.apk')
        with self.assertRaises(ValueError):v.check(final=True)
        Path('View.kt').write_text('changed')
        with self.assertRaisesRegex(ValueError,'复验'):v.check(['home'])
    def test_missing_or_stale(self):
        path=v.ROOT/'live'
        record=v.read(path)
        for change in [dict(reviewer='dev'),dict(fixes=['x']*4),dict(result='fail'),dict(fingerprint='old')]:
            self.write(path,dict(record,**change))
            with self.assertRaises(ValueError):v.check(['home'])
        self.write(path,record)
        (v.ROOT/'live.png').write_bytes(b'stale')
        with self.assertRaisesRegex(ValueError,'变更'):v.check(['home'])
    def test_final(self):
        Path('release.apk').write_bytes(b'release')
        self.write(v.ROOT/'final.json',dict(reviewer='review',notes='checked',result='pass',samples=['home'],issues=[],pendingRechecks=[],unregisteredSupplements=[],commit=self.commit,indexSha=v.digest(v.ROOT/'index.json'),debug=v.digest('live.apk'),release=v.digest('release.apk')))
        self.assertTrue(v.check(final=True,apk='live.apk',release='release.apk'))
        Path('release.apk').write_bytes(b'other')
        with self.assertRaises(ValueError):v.check(final=True,apk='live.apk',release='release.apk')
