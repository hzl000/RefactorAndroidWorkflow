"""Run from repo root: python3 -B tools/release.py SKILL 1.2.3 '更新说明'."""
import sys,json
from pathlib import Path
name,number,notes=sys.argv[1:]
root=Path('skills')/name
sys.path.insert(0,str(root/'scripts'))
from workflow_version import files,version,read
p=root/'version.json'
if p.exists() and version(number)<=version(read(p)['version']):
    raise SystemExit('版本号需要递增')
version(number)
manifest=files(root)
manifest.pop('version.json',None)
p.write_text(json.dumps(dict(version=number,notes=notes,files=manifest),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
