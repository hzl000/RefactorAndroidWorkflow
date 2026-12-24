"""Local EX Mini client for guard.js. Pass Figma file URLs, never tab numbers."""
import argparse,json,urllib.request,urllib.error,pathlib,re,os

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

def doctor():
    port = local_port()
    settings = api('ex/settings')
    if not isinstance(settings,dict) or settings.get('exMcpEnabled') is not True or parse_port(settings.get('exMcpPort')) != port:
        raise ValueError('请核对 EX Mini 本地 MCP 开关和实际端口')
    tabs = api('ex/tabs')['tabs']
    print(f'EX Mini 本地接口正常，端口 {port}，当前窗口 {len(tabs)} 个标签页。尚未验证文件写入权限。')


def api(path,data=None):
    url=f"http://127.0.0.1:{local_port()}/api/"
    req=urllib.request.Request(url+path,None if data is None else json.dumps(data).encode(),{'Content-Type':'application/json'})
    try:
        with urllib.request.urlopen(req,timeout=90) as response:
            res=json.load(response)
    except (OSError,ValueError) as exc:
        raise RuntimeError(f'EX Mini 接口请求失败（端口 {local_port()}）。检查客户端、MCP 开关和端口。可指定 EX_MINI_PORT 或写入 {PORT_FILE}。原因：{exc}') from exc
    if not res.get('ok'):raise ValueError(str(res.get('error'))[:500])
    return res['data']
def file(link):
    m=re.match(r'https://(?:www\.)?figma\.com/(?:design|file)/([^/?#]+)',link)
    return m[1] if m else None

class Mini:
    def run(self,key,code,description):
        tabs=[t for t in api('ex/tabs')['tabs'] if file(t['url'])==key]
        if len(tabs)!=1:raise RuntimeError('请在 EX Mini 当前窗口打开唯一目标文件')
        return api('figma/eval',dict(tabId=tabs[0]['tabId'],code=code))['result']
