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
def run(f,op='inspect',**kw):
    tabs=[t for t in api('ex/tabs')['tabs'] if f and file(t['url'])==f]
    if len(tabs)!=1:raise ValueError('请在 EX Mini 当前窗口打开且只打开一次对应文件')
    data=dict(op=op,**kw)
    code='const request='+json.dumps(data)+';\n'+pathlib.Path(__file__).with_name('guard.js').read_text()
    result=api('figma/eval',dict(tabId=tabs[0]['tabId'],code=code))['result']
    if op=='inspect' and result['file']!=f:raise ValueError('文件身份异常')
    return result
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('op',choices=['doctor','inspect','init','migrate','check','repair','save'])
    parser.add_argument('link',nargs='?')
    parser.add_argument('--original')
    parser.add_argument('--progress',type=pathlib.Path)
    parser.add_argument('--rev',type=int)
    parser.add_argument('--reopen',action='append',default=[])
    args=parser.parse_args()
    if args.op=='doctor':
        return doctor()
    if not args.link:parser.error('需要 Figma 文件链接')
    b=file(args.link)
    current=run(b)
    state=current['state']
    if args.op=='inspect':
        print(json.dumps(dict(needsMigration=current['needsMigration'],motions=current['signature']['motions'],progress=state and state['progress'],rev=state and state['rev'],counts={k:len(v) for k,v in current['signature'].items()},errors=current['errors'],missing=current['missing']),ensure_ascii=False))
        return
    params={'b':b}
    if args.op in ('init','migrate'):
        a=file(args.original or '')
        if not a or a==b:raise ValueError('需要不同的原稿和副本')
        if args.op=='init' and state:raise ValueError('已初始化')
        if args.op=='migrate' and (not current['needsMigration'] or state['a']!=a or state['b']!=b):
            raise ValueError('仅允许用原始 A 迁移旧版 B')
        src=run(a)
        if src['state'] or src['errors'] or src['missing'] or src['signature']!=current['signature']:raise ValueError('原稿异常或副本不匹配')
        params.update(a=a,baseline=src['signature'])
    else:
        if not state or state['b']!=b:raise ValueError('未初始化或文件不一致')
        params.update(a=state['a'])
        if args.op=='save':
            if args.rev!=state['rev'] or not args.progress:raise ValueError('重新读取进度和版本')
            progress=json.loads(args.progress.read_text())
            if not isinstance(progress,dict) or not {'done','style','issues','next'}<=progress.keys():raise ValueError('进度字段不完整')
            params.update(rev=args.rev,progress=progress,reopen=args.reopen)
    result=run(b,args.op,**params)
    print(json.dumps(result,ensure_ascii=False))
    if not result['ok']:raise SystemExit(1)
if __name__=='__main__':main()
