import http.server, os, sys, mimetypes
ROOT=sys.argv[1]; PORT=int(sys.argv[2])
mimetypes.add_type('image/webp','.webp'); mimetypes.add_type('application/javascript','.js'); mimetypes.add_type('text/css','.css')
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(s,*a,**k): super().__init__(*a,directory=ROOT,**k)
    def log_message(s,*a): pass
    def do_GET(s):
        p=s.path.split('?')[0].split('#')[0]
        if p!='/' and '.' not in os.path.basename(p) and os.path.isfile(ROOT+p+'.html'): s.path=p+'.html'
        return super().do_GET()
http.server.ThreadingHTTPServer(('127.0.0.1',PORT),H).serve_forever()
