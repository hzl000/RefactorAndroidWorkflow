import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from design import audit


def document(key, ids):
    links = [json.dumps([scope, 'Dialog', 'Default', False, node])
             for scope, node in zip(['home', 'files'], ids)]
    return dict(file=key, locations={'home':key}, index='1:1', errors=[], missing=[],
                signature=dict(owners=['home','files'], links=links, actions=[], motions=[]),
                state=None)


class BaselineTest(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.b = document('import', ['9','9'])
        self.b['state'] = dict(a='designer', b='source', rev=1,
                               progress=dict(done=['home','files']))
        self.a = document('developer', ['1','1'])

    def check(self, original):
        def read(key):
            self.calls.append(key)
            return {'import':self.b,'developer':self.a}[key]
        return audit('import','delivery',reader=read,imported=True,original=original)

    def test_cross_account(self):
        result = self.check('developer')
        self.assertEqual(self.calls,['import','developer'])
        self.assertTrue(result['compared'])
        self.assertEqual(result['designA'],'designer')
        self.assertEqual(result['originalLocations']['home'],'developer')
        self.assertFalse(any(i['level']=='P0' for i in result['issues']))

    def test_no_fallback(self):
        for key in (None,'import','source','inaccessible','developer'):
            self.a['file']='wrong'
            result=self.check(key)
            self.assertFalse(result['compared'])
            self.assertTrue(any(i['level']=='P0' and i['pending'] for i in result['issues']))
        self.assertNotIn('designer',self.calls)

    def test_split_component(self):
        self.a=document('developer',['1','2'])
        self.assertTrue(any(i['level']=='P0' for i in self.check('developer')['issues']))


if __name__=='__main__':
    unittest.main()
