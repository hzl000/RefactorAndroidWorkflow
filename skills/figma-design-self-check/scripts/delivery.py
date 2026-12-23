"""Check animations/ in a designer ZIP against B's protected inventory."""
import base64,json,sys,zipfile,math
from io import BytesIO
from pathlib import Path


def validate_layers(doc):
    assets={}
    for asset in doc.get('assets',[]):
        name=asset.get('id')
        if not isinstance(name,str) or not name or name in assets:
            raise ValueError('素材缺少唯一 ID')
        assets[name]=asset
        if 'p' in asset:
            header,_,payload=asset['p'].partition(',')
            if not header.startswith('data:image/') or not header.endswith(';base64') or not payload:
                raise ValueError('图片必须内嵌')
            from PIL import Image
            with Image.open(BytesIO(base64.b64decode(payload,validate=True))) as image:
                image.verify()
    seen=set()
    def visit(layers,stack):
        if not isinstance(layers,list) or not layers:
            raise ValueError('图层列表为空或无效')
        for layer in layers:
            if not isinstance(layer,dict) or type(layer.get('ty')) is not int:
                raise ValueError('缺少有效图层类型')
            kind=layer['ty']
            if kind not in (0,2) and 'refId' not in layer:continue
            ref=layer.get('refId')
            if ref not in assets or ref in stack:raise ValueError('缺失素材或循环引用')
            asset=assets[ref]
            if kind==2 and not asset.get('p'):raise ValueError('图片资源缺失')
            if kind==0 and ref not in seen:
                visit(asset.get('layers'),stack|{ref})
                seen.add(ref)
    visit(doc['layers'],set())
    for name,asset in assets.items():
        if 'layers' in asset and name not in seen:visit(asset['layers'],{name})

def verify(motions,archive):
    errors=[]
    expected={'animations/'+m['id']+'.'+m['format']:m for m in motions if m['format']!='code'}
    results={}
    with zipfile.ZipFile(archive) as z:
        names=[i.filename for i in z.infolist() if not i.is_dir() and not i.filename.startswith('__MACOSX/') and not i.filename.endswith('/.DS_Store')]
        for name in sorted(set(names)|set(expected)):
            if name not in expected or names.count(name)!=1:
                errors.append([name,'多出、缺失或重复']);continue
            try:
                data=z.read(name)
                if name.endswith('.json'):
                    d=json.loads(data.decode('utf-8-sig'))
                    if not all(isinstance(d.get(k),(int,float)) and math.isfinite(d[k]) for k in ('w','h','fr','ip','op')) or min(d['w'],d['h'],d['fr'])<=0 or d['op']<=d['ip'] or not isinstance(d.get('layers'),list) or not d['layers']:
                        raise ValueError('无效 Lottie 参数或空图层')
                    validate_layers(d)
                else:
                    from PIL import Image
                    with Image.open(BytesIO(data)) as im:
                        if im.format!='GIF' or im.n_frames<2:raise ValueError('需要多帧 GIF')
                        for i in range(im.n_frames):im.seek(i);im.load()
                results[expected[name]['id']]='格式通过'
            except Exception as exc:errors.append([name,str(exc)])
    return {'files':results,'errors':errors,'notesRequired':[m['id'] for m in motions if m['format']=='code']}

