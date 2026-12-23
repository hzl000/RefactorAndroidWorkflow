import os,tempfile,pathlib,json,threading,http.server,sys
sys.path.insert(0,'skills/figma-ai-redesign/scripts')
import ex_guard as g
class Handler(http.server.BaseHTTPRequestHandler):
 def do_GET(self):
  data={'exMcpEnabled':True,'exMcpPort':self.server.server_port} if self.path=='/api/ex/settings' else {'tabs':[]}
  self.send_response(200);self.end_headers();self.wfile.write(json.dumps(dict(ok=True,data=data)).encode())
with tempfile.TemporaryDirectory() as tmp,http.server.HTTPServer(('127.0.0.1',0),Handler) as h:
 threading.Thread(target=h.serve_forever,daemon=True).start()
 os.environ.pop('EX_MINI_PORT',None)
 g.PORT_FILE=pathlib.Path(tmp)/'port'
 assert g.local_port()==3846
 g.PORT_FILE.write_text(str(h.server_port))
 g.doctor()
 os.environ['EX_MINI_PORT']='12345'
 assert g.local_port()==12345
 for bad in ('0','65536','abc','127.0.0.1:3846'):
  try:g.parse_port(bad)
  except ValueError:continue
  raise AssertionError(bad)
 h.shutdown()
