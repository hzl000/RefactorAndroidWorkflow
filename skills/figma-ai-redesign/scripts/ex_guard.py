"""Local EX Mini client for guard.js. Pass Figma file URLs, never tab numbers."""
import argparse,json,urllib.request,pathlib,re
url='http://127.0.0.1:3846/api/'
def api(path,data=None):
    req=urllib.request.Request(url+path,None if data is None else json.dumps(data).encode(),{'Content-Type':'application/json'})
    res=json.load(urllib.request.urlopen(req,timeout=90))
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
    parser.add_argument('op',choices=['inspect','init','check','repair','save'])
    parser.add_argument('link')
    parser.add_argument('--original')
    parser.add_argument('--progress',type=pathlib.Path)
    parser.add_argument('--rev',type=int)
    args=parser.parse_args()
    b=file(args.link)
    current=run(b)
    state=current['state']
    if args.op=='inspect':
        print(json.dumps(dict(motions=current['signature']['motions'],progress=state and state['progress'],rev=state and state['rev'],counts={k:len(v) for k,v in current['signature'].items()},errors=current['errors'],missing=current['missing']),ensure_ascii=False))
        return
    params={'b':b}
    if args.op=='init':
        a=file(args.original or '')
        if not a or a==b or state:raise ValueError('需要不同的原稿与未初始化的新副本')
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
            params.update(rev=args.rev,progress=progress)
    result=run(b,args.op,**params)
    print(json.dumps(result,ensure_ascii=False))
    if not result['ok']:raise SystemExit(1)
if __name__=='__main__':main()
