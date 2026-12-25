import json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from sync_baseline import sync


class Sync(unittest.TestCase):
    @patch('sync_baseline.git',return_value='current')
    def test_snapshot_and_guard(self,git):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            base=root/'docs/analysis'
            folder=base/'round'
            folder.mkdir(parents=True)
            def write(p,x):p.write_text(json.dumps(x))
            data=dict(scope=dict(baseline='old',remoteCommit='current',variant='debug'),
                      modules=[dict(id='V001')],approvedUpdates=['V001'],decisions={'V001':'采纳'})
            write(folder/'module-decisions.json',data)
            for f in ('ui-map.json','ACTION_MAP.json'):write(base/f,dict(commit='old'))
            sync(root,folder,'archive')
            with self.assertRaises(ValueError):sync(root,folder,'archive')
            with self.assertRaises(ValueError):sync(root,folder,'verify')
            self.assertEqual(json.loads((folder/'before-sync/ui-map.json').read_text())['commit'],'old')
            data['modules'][0]['requires']=['V002']
            write(folder/'module-decisions.json',data)
            with self.assertRaisesRegex(ValueError,'依赖'):sync(root,folder,'verify')
