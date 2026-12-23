"""Run from repository root with python3 tests/delivery.py."""
import io,json,sys,zipfile
sys.path.insert(0,'skills/figma-ai-redesign/scripts')
from check_delivery import verify

def errors(layers,assets=None):
    data=dict(w=100,h=100,fr=30,ip=0,op=60,layers=layers,assets=assets or [])
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:
        z.writestr('animations/ANIM_Test.json',json.dumps(data))
    return verify([dict(id='ANIM_Test',format='json')],buf)['errors']

assert not errors([{'ty':4,'shapes':[]}])
assert errors([None])
assert errors([{}])
assert errors([{'ty':2,'refId':'missing'}])
assert errors([{'ty':0,'refId':'loop'}],[{'id':'loop','layers':[{'ty':0,'refId':'loop'}]}])
assert errors([{'ty':2,'refId':'image'}],[{'id':'image','p':'external.png'}])
print('delivery regression passed')
