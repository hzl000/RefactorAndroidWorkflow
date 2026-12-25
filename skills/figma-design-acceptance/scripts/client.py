"""Local EX Mini client for read-only self-check."""
import time,json,urllib.request,urllib.error,pathlib,re,os

PORT_FILE = pathlib.Path.home() / '.config' / 'figma-ai-redesign' / 'port'

def parse_port(value):
    value = str(value).strip()
    if not re.fullmatch(r'[0-9]{1,5}', value) or not 1 <= int(value) <= 65535:
        raise ValueError('EX Mini 端口必须为 1 到 65535 之间的整数')
    return int(value)

def local_port():
    if 'EX_MINI_PORT' in os.environ:
        return parse_port(os.environ['EX_MINI_PORT'])
    if PORT_FILE.is_file():
        return parse_port(PORT_FILE.read_text(encoding='utf-8'))
    return 3846

def api(path,data=None):
    url=f"http://127.0.0.1:{local_port()}/api/"
    req=urllib.request.Request(url+path,None if data is None else json.dumps(data).encode(),{'Content-Type':'application/json'})
    try:
        with urllib.request.urlopen(req,timeout=90) as response:
            res=json.load(response)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(exc.read().decode()[:300]) from exc
    except (OSError,ValueError) as exc:
        raise RuntimeError(f'EX Mini 接口请求失败（端口 {local_port()}）。检查客户端、MCP 开关和端口。可指定 EX_MINI_PORT 或写入 {PORT_FILE}。原因：{exc}') from exc
    if not res.get('ok'):raise ValueError(str(res.get('error'))[:500])
    return res['data']
def file(link):
    m=re.match(r'https://(?:www\.)?figma\.com/(?:design|file)/([^/?#]+)',link)
    return m[1] if m else None

def mini_snapshot(key,open_tab=True):
    if not isinstance(key,str) or not re.fullmatch('[A-Za-z0-9_-]+',key):
        raise ValueError('无效 Figma 文件标识')
    def matching():
        current=api('ex/tabs')
        tabs=list(current['tabs'])
        for w in api('ex/windows'):
            if w['id']!=current.get('windowId'):
                tabs.extend(api('ex/tabs?windowId='+w['id'])['tabs'])
        return [t for t in tabs if file(t.get('url',''))==key]
    tabs=matching()
    opened=not tabs and open_tab
    if opened:
        api('ex/tabs',dict(url='https://www.figma.com/design/'+key+'/',activate=True))
    code=pathlib.Path(__file__).with_name('inspect.js').read_text()
    reason='目标文件未打开或无权限'
    for attempt in range(20 if opened else 2):
        if attempt or opened:
            time.sleep(1)
            tabs=matching()
        for tab in tabs:
            if tab.get('loading'):continue
            try:
                result=api('figma/eval',dict(windowId=tab['windowId'],tabId=tab['tabId'],code=code))['result']
            except (RuntimeError,ValueError,KeyError) as exc:
                reason='无法读取设计页，请检查权限、插件会话和 INDEX'
                continue
            if result['file']!=key:raise ValueError('文件身份不匹配')
            return result
    raise ValueError(reason)

from figma_mcp import FigmaMCP, channel
import hashlib,sys

def official_snapshot(key):
    here=pathlib.Path(__file__).parent
    source='async function inspect(){\n'+(here/'inspect.js').read_text()+'\n}\n'
    source+=(here/'sha256.js').read_text()+'\n'+(here/'snapshot.js').read_text()
    offset=0
    chunks=[]
    digest=None
    with FigmaMCP() as mcp:
        while True:
            code='const offset='+str(offset)+';\n'+source
            part=mcp.run(key,code,'只读核对 Android UI 功能绑定及组件引用')
            if digest is None:
                digest=part['hash']
                size=part['length']
            data=part['slice']
            if (part['hash']!=digest or part['length']!=size or part['offset']!=offset
                    or not data or offset+len(data)>size):
                raise ValueError('分段读取期间数据变化或返回异常，请重新检查')
            chunks.append(data)
            offset+=len(data)
            if offset==size:break
    raw=''.join(chunks)
    if hashlib.sha256(raw.encode('ascii')).hexdigest()!=digest:
        raise ValueError('快照校验失败')
    doc=json.loads(raw)
    if doc['file']!=key:raise ValueError('文件身份不匹配')
    table=doc.pop('table')
    for name in ('actions','links'):
        doc['signature'][name]=[json.dumps([table[i] for i in row],ensure_ascii=False,separators=(',',':'))
                                for row in doc['signature'][name]]
    doc['nodes']={node:[table[i] for i in row] for node,*row in doc['nodes']}
    for name in ('resources','instances'):
        doc[name]=[[table[scope],node,*[table[i] for i in row]] for scope,node,*row in doc[name]]
    return doc

def snapshot(key,open_tab=True):
    if not isinstance(key,str) or not re.fullmatch('[A-Za-z0-9_-]+',key):
        raise ValueError('无效 Figma 文件标识')
    mode=channel()
    if mode!='official':
        try:
            doc=mini_snapshot(key,open_tab)
            return dict(doc,channel='mini')
        except (RuntimeError,ValueError,KeyError) as exc:
            if mode=='mini' or str(exc)=='文件身份不匹配':raise
            print('EX Mini 读取失败，尝试官方 MCP',file=sys.stderr)
    return dict(official_snapshot(key),channel='official')
