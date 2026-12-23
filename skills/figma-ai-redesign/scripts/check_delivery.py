"""Check animations/ in a designer ZIP against B's protected inventory."""
import json,sys,zipfile,hashlib,math
from io import BytesIO
from pathlib import Path
from ex_guard import file,run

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
                    if any(x.get('p') and not x['p'].startswith('data:') for x in d.get('assets',[])):
                        raise ValueError('存在外部素材，请内嵌后重交')
                else:
                    from PIL import Image
                    with Image.open(BytesIO(data)) as im:
                        if im.format!='GIF' or im.n_frames<2:raise ValueError('需要多帧 GIF')
                        for i in range(im.n_frames):im.seek(i);im.load()
                results[expected[name]['id']]=hashlib.sha256(data).hexdigest()
            except Exception as exc:errors.append([name,str(exc)])
    return {'files':results,'errors':errors,'notesRequired':[m['id'] for m in motions if m['format']=='code']}

if __name__=='__main__':
    b=file(sys.argv[1])
    doc=run(b)
    if not doc['state'] or doc['state']['b']!=b or doc['errors'] or doc['missing']:sys.exit('请先恢复 B 的映射')
    report=verify(doc['signature']['motions'],Path(sys.argv[2]))
    print(json.dumps(report,ensure_ascii=False,indent=2))
    sys.exit(int(bool(report['errors'])))
