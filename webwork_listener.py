import json, queue, threading, time, uuid
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
EVENTS = queue.Queue(maxsize=100)
TOKEN = 'deskghost-local-demo-7f3a9c'
SESSION = uuid.uuid4().hex
LOCK = threading.Lock()
FACE_EVENTS = deque(maxlen=64)
SEQUENCE = 0

def publish_face(status):
    global SEQUENCE
    if status not in ('drowsy','yawn','away','return'): raise ValueError(status)
    with LOCK:
        SEQUENCE += 1
        FACE_EVENTS.append({'id':SEQUENCE,'status':status,'time':time.time()})

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url=urlsplit(self.path)
        if url.path != '/face-events' or self.headers.get('X-DeskGhost') != TOKEN:
            self.send_error(403); return
        q=parse_qs(url.query)
        try: after=int(q.get('after',['0'])[0])
        except ValueError: self.send_error(400); return
        with LOCK:
            if q.get('session',[''])[0] != SESSION:
                after=0
            events=[e for e in FACE_EVENTS if e['id']>after and time.time()-e['time']<60]
            data=json.dumps({'session':SESSION,'cursor':SEQUENCE,'events':events}).encode()
        self.send_response(200); self.send_header('Content-Type','application/json'); self.send_header('Cache-Control','no-store'); self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
    def do_POST(self):
        if self.path != '/result' or self.headers.get('X-DeskGhost') != TOKEN:
            self.send_error(403); return
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=256: raise ValueError()
            status=json.loads(self.rfile.read(n))['status']
            if status not in ('correct','incorrect','unanswered'): raise ValueError()
            EVENTS.put_nowait(status)
        except (ValueError, KeyError, TypeError, queue.Full):
            self.send_error(400); return
        self.send_response(200); self.end_headers(); self.wfile.write(b'OK')
    def log_message(self,*args): pass

def start_server():
    server=ThreadingHTTPServer(('127.0.0.1',8765),Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return server
