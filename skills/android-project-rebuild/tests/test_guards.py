import json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from evidence import evidence,verify,source_files
from preflight import attachments
from apk_check import metadata,verify_payload,check

def write(path,data):
    path.write_text(json.dumps(data))

class Guards(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name).resolve()
        self.h=self.base/'development-handoff/r1'
        self.f=self.base/'design-acceptance/r1-import-01'
        for p in (self.h,self.f):p.mkdir(parents=True)
        scope=dict(rev=1,original='a',file='b',sourceB='source')
        self.data=dict(验收基准=scope,模块版本={'x':'1'},组件关系=[['owner','button']],动画={})
        for p in (self.h,self.f):write(p/'mapping.json',self.data)
        write(self.h/'acceptance-readback.json',dict(scope=scope))
        self.report=self.f/'report.md'
        self.report.write_text('# 第 1 版\n\n**有条件通过**\n'+' '.join(
            'https://www.figma.com/design/'+x+'/' for x in ['a','b','source']))
        write(self.h/'acceptance-proof.json',evidence(self.base,self.h,self.f))

    def test_report(self):
        verify(self.base,self.h)
        text=self.report.read_text()
        for changed in [text.replace('有条件通过','不通过'),text+'新待办',text.replace('第 1','第 2'),text.replace('/a/','/x/')]:
            self.report.write_text(changed)
            with self.assertRaises(ValueError):verify(self.base,self.h)
        self.report.unlink()
        with self.assertRaises(OSError):verify(self.base,self.h)

    def test_components(self):
        for rows in [[],[['owner','other']]]:
            write(self.h/'mapping.json',dict(self.data,组件关系=rows))
            with self.assertRaises(ValueError):verify(self.base,self.h)

    def test_variant(self):
        v=dict(current='commit',variant='debug')
        ui=dict(sourceVersion='source.json')
        write(self.base/'source.json',dict(commit='commit',variant='debug'))
        dec=self.h/'module-decisions.json'
        files=source_files(self.base,v,ui,ui,dec)
        self.assertIn(self.base/'action-readback.json',files)
        self.assertIn(self.base/'source.json',files)
        with self.assertRaises(ValueError):source_files(self.base,dict(v,variant='wrong'),ui,ui,dec)
        write(dec,dict(scope=dict(variant='bad')))
        with self.assertRaises(ValueError):source_files(self.base,v,ui,ui,dec)

    def test_timing_cannot_replace_file_digest(self):
        m=dict(x=dict(file='animations/x.json',timing='500ms'))
        with self.assertRaises(ValueError):attachments(m,None,{'x':'json'})
        self.assertEqual(attachments({'x':{'timing':'500ms'}},None,{'x':'code'}),[])

    def test_build_metadata(self):
        metadata('1.0.0 (1)','2026-12-01T11:00:00Z')
        for v,t in [('invalid','2026-12-01T11:00:00Z'),('1.0.0 (1)','invalid'),('1.0.0 (1)','2026-12-01T11:00:00')]:
            with self.assertRaises(ValueError):metadata(v,t)

    def test_build_identity(self):
        d={'version':'1.0.0 (1)','files':{'debug.apk':'x','release.apk':'x'}}
        with self.assertRaises(ValueError):verify_payload(self.h,d)
        apk=self.h/'debug.apk'
        apk.write_text('not an APK')
        with self.assertRaises(ValueError):check(apk,True,d['version'])
        d['files']['release.apk']='y'
        with patch('apk_check.check',side_effect=[('a',['x']),('a',['y'])]):
            with self.assertRaises(ValueError):verify_payload(self.h,d)
        with patch('apk_check.check',return_value=('a',['x'])):
            verify_payload(self.h,d)
