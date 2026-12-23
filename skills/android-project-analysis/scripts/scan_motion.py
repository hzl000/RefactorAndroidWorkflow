"""List dynamic resource and implementation candidates. Confirm usage manually."""
from pathlib import Path
import re, json, sys
root=Path(sys.argv[1])
pattern=re.compile(r'Lottie|ViewFlipper|animated-image|animation-list|animated-vector|AnimatedImageDrawable|GifDrawable|GifDecoder|\.gif\b|rememberInfiniteTransition|animate\w*AsState|AnimatedVisibility|AnimatedContent|ObjectAnimator|ValueAnimator|AnimationDrawable|Animatable\(')
out=[]
for p in sorted(root.rglob('*')):
    if not p.is_file() or any(x in p.parts for x in ('build','.git','.gradle')): continue
    ext=p.suffix.lower()
    if ext in ('.gif','.lottie','.tgs'):
        out.append([str(p),0,ext])
    elif ext=='.json':
        try: d=json.loads(p.read_text(encoding='utf-8-sig'))
        except (ValueError,OSError): continue
        if isinstance(d,dict) and {'fr','ip','op','layers'}<=d.keys():
            out.append([str(p),0,'Lottie',{k:d.get(k) for k in ('w','h','fr','ip','op')}])
    elif ext in ('.kt','.java','.xml'):
        for i,line in enumerate(p.read_text(errors='replace').splitlines(),1):
            if pattern.search(line):out.append([str(p),i,line.strip()[:220]])
print(json.dumps(out,ensure_ascii=False,indent=2))
