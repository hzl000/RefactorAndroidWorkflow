"""Report candidates only. Run separately for each custom source set."""
import argparse, hashlib, json, re
from pathlib import Path
from collections import defaultdict

def records(root):
    for p in sorted(root.rglob('*')):
        if not p.is_file() or p.is_symlink() or not p.resolve().is_relative_to(root.resolve()):
            continue
        rel=p.relative_to(root)
        if set(rel.parts)&{'build','.git','.gradle','delivery','docs'}:
            continue
        kind=p.suffix.lower()
        if kind in ('.kt','.java','.kts'):
            lines=[]
            for n,line in enumerate(p.read_text(encoding='utf8').splitlines(),1):
                line=line.strip()
                if line.startswith(('package ','import ','//','/*','*')) or len(line)<4:
                    continue
                lines.append((n,line))
            for i in range(len(lines)-7):
                span=lines[i:i+8]
                source='\n'.join(x[1] for x in span)
                tokens=re.findall(r'[A-Za-z_$][\w$]*|\d+|[^\s]',source)
                # Within a window identical identifiers must still refer to each other.
                names={}
                keep={'if','else','when','for','fun','val','var','return','try','catch','class','null','true','false','throw','override'}
                norm=[names.setdefault(t,str(len(names))) if t.isidentifier() and t not in keep else t for t in tokens]
                yield ('结构相似',hashlib.sha256(' '.join(norm).encode()).digest()),(str(rel),span[0][0])
        elif kind in {'.gif','.webp','.png','.jpg','.jpeg','.svg','.json','.xml','.lottie','.ttf','.otf'}:
            yield ('相同资源',hashlib.sha256(p.read_bytes()).digest()),(str(rel),None)

def review(old,new):
    if not old.is_dir() or not new.is_dir() or old.resolve()==new.resolve():
        raise ValueError('请选择两个不同的有效源码目录')
    index=defaultdict(list)
    for sig,loc in records(old):
        index[sig].append(loc)
    seen=set()
    for sig,loc in records(new):
        for prior in index.get(sig,[]):
            key=(sig[0],prior[0],loc[0])
            if key in seen:
                continue
            seen.add(key)
            yield dict(reason=sig[0],original=prior,current=loc)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('old',type=Path)
    p.add_argument('new',type=Path)
    a=p.parse_args()
    print(json.dumps({'manualReviewRequired':True,'firstMatchPerPair':list(review(a.old,a.new))},ensure_ascii=False,indent=2))
