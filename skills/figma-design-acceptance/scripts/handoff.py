"""Developer-only checks of the binding references in a handoff."""
import json
from urllib.parse import urlsplit,parse_qs
from pathlib import Path
from collections import Counter

def check(ok,message):
    if not ok:raise ValueError(message)

def save_readback(path,result,snapshots):
    check(result['compared'] and not any(i['level']=='P0' for i in result['issues']),'A/B 未完整对照')
    scope={k:result[k] for k in ('original','file','sourceB','rev')}
    nodes={}
    for side,key in [('A',scope['original']),('B',scope['file'])]:
        s=snapshots[key]
        check(s['file']==key and s['nodes'],side+' 缺少回读')
        nodes[side]=s['nodes']
    state=snapshots[scope['file']]['state']
    check(state['rev']==scope['rev'] and state['b']==scope['sourceB'],'回读版本不符')
    with Path(path).open('x',encoding='utf8') as f:
        json.dump(dict(scope=scope,nodes=nodes,versions=result['versions']),f,ensure_ascii=False,indent=2)

def locator(row):
    return tuple(row[k] for k in ('owner','variant','action','slot'))

def target(url):
    u=urlsplit(url)
    parts=u.path.strip('/').split('/')
    check(u.scheme=='https' and u.netloc in ('www.figma.com','figma.com') and len(parts)>=2
          and parts[0] in ('design','file'),'无效 Figma 链接')
    return parts[1],parse_qs(u.query).get('node-id',[])

def verify_handoff(base,folder,mapping,data):
    read=json.loads((folder/'acceptance-readback.json').read_text())
    scope=read['scope']
    check(data.get('验收基准')==scope and data['模块版本']==read['versions'],'验收副本或修订号不符')
    ui=json.loads((base/'ui-map.json').read_text())
    check(target(ui['figmaA']['url'])[0]==scope['original'],'原稿不符')
    check(Counter(map(locator,data['actions']))==Counter(tuple(b[:4]) for b in mapping['bindings']),'交接绑定不一致')
    for row in data['actions']:
        key=locator(row)
        ref=mapping['actions'][key[2]]
        msg=' / '.join(map(str,key))
        check(all(row.get(k)==ref[k] and ref[k] for k in ('source','callback')),msg+' 源码或回调不符')
        p=(base/row['prd']).resolve()
        check((base/'prd').resolve() in p.parents and p.suffix=='.md' and p.is_file(),msg+' PRD 无效')
        for side,field in [('A','original'),('B','file')]:
            file,ids=target(row[side])
            check(file==scope[field] and len(ids)==1 and
                  read['nodes'][side].get(ids[0].replace('-',':'))==list(key),msg+' '+side+' 节点不符')

if __name__=='__main__':
    import sys
    base=Path('docs/analysis')
    folder=Path(sys.argv[1])
    verify_handoff(base,folder,json.loads((base/'ACTION_MAP.json').read_text()),
                   json.loads((folder/'mapping.json').read_text()))
    print('交接定位核对通过')
