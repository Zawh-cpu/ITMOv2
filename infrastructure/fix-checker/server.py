"""No credentials, host mounts or shell; one allowlisted demo function only."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
import sys


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, data):
        raw=json.dumps(data).encode()
        self.send_response(status);self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)

    def do_GET(self):
        self.reply(200 if self.path=='/health' else 404,{'status':'ok'})

    def do_POST(self):
        if self.path!='/check':
            self.reply(404,{'error':'Not found'});return
        try:
            length=int(self.headers.get('Content-Length','0'))
            if not 0<length<65536:raise ValueError('Invalid payload length')
            payload=json.loads(self.rfile.read(length))
            process=subprocess.run([sys.executable,'-I',str(Path(__file__).with_name('runner.py'))],
                input=json.dumps({'source':payload['source']}),text=True,capture_output=True,timeout=4)
            if process.returncode:
                self.reply(200,{'passed':False,'rejected':True,'reason':'Managed-source validation or execution failed'})
            else:self.reply(200,json.loads(process.stdout))
        except (ValueError,KeyError,subprocess.TimeoutExpired):
            self.reply(400,{'passed':False,'reason':'Invalid source payload or execution timeout'})

    def log_message(self, fmt, *args):
        pass


ThreadingHTTPServer(('0.0.0.0',8080),Handler).serve_forever()
