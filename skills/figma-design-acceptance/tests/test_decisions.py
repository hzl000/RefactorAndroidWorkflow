import json
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from module_decisions import render


class Decisions(unittest.TestCase):
    def test_partial_choices_and_revision(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            source=root/'source-impact.json'
            rows=[dict(id=k,module=k,change='change',verify='check',evidence='file',requires=deps)
                  for k,deps in [('V001',[]),('V002',['V001']),('V003',[])]]
            data=dict(baseline='a',remoteCommit='b',reviewedModules=rows)
            source.write_text(json.dumps(data))
            self.assertFalse(render(root)['approvedUpdates'])
            r=render(root,['V002=采纳','V003=沿用基准'])
            self.assertEqual(r['blockedUpdates'],{'V002':['V001']})
            self.assertEqual(r['decisions']['V001'],'待决定')
            self.assertEqual(render(root,['V001=采纳'])['approvedUpdates'],['V001','V002'])
            r=render(root,['V001=暂缓'])
            self.assertEqual(r['approvedUpdates'],[])
            self.assertEqual(len(r['history']),3)
            self.assertEqual(r['decisions']['V003'],'沿用基准')
            data['remoteCommit']='new'
            source.write_text(json.dumps(data))
            with self.assertRaises(ValueError):render(root,['V001=采纳'])
