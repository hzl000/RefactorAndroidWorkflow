import json,tempfile,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from baseline_ledger import carry,publish,reviewed
from handoff import verify_handoff

class Regression(unittest.TestCase):
    def test_decision_carry(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            d=dict(scope=dict(baseline='old',remoteCommit='candidate',variant='debug'),
                   approvedUpdates=['x'],modules=[dict(id=k,module=k) for k in 'xyz'],
                   decisions=dict(x='采纳',y='暂缓',z='不采纳，另行定义'))
            with self.assertRaises(ValueError):reviewed(base,base,d,'picked')
            rec=dict(d,current='picked',evidence='review',baselineFiles=['x'],remoteCommitFiles=['y','z'])
            (base/'integration-review.json').write_text(json.dumps(rec))
            with patch('baseline_ledger.git',side_effect=['x','y\nz']):
                reviewed(base,base,d,'picked')
            publish(base,d,'picked')
            out=dict(variant='debug',warnings=[],baseline='picked')
            carry(base,out)
            self.assertEqual(out['pendingModules']['y']['selected'],'old')
            self.assertEqual(out['excludedModules']['z']['candidate'],'candidate')
            self.assertEqual(out['moduleBaselines']['x']['selected'],'picked')
    def test_wrong_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            (base/'prd').mkdir()
            (base/'prd/x.md').write_text('X')
            url='https://www.figma.com/design/'
            (base/'ui-map.json').write_text(json.dumps(dict(figmaA=dict(url=url+'A'))))
            scope=dict(original='A',file='B',sourceB='src',rev=3)
            key=['page','v','x','s']
            nodes={k:{'1:2':key} for k in 'AB'}
            (base/'acceptance-readback.json').write_text(json.dumps(dict(scope=scope,nodes=nodes,versions={})))
            ref=dict(source={'line':1},callback='tap')
            row=dict(owner='page',variant='v',action='x',slot='s',prd='prd/x.md',**ref,
                     **{k:url+k+'?node-id=1-2' for k in 'AB'})
            def run(**changes):
                verify_handoff(base,base,dict(actions={'x':ref},bindings=[key]),
                    dict(验收基准=scope,模块版本={},actions=[dict(row,**changes)]))
            run()
            for k,v in [('source',{}),('callback','other'),('prd','prd/no.md'),('B',row['A']),('A',row['A']+'0')]:
                with self.assertRaises(ValueError):run(**{k:v})
