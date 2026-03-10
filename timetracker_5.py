#!/usr/bin/env python3
import http.server, json, os, sys, time
import urllib.request, urllib.error
from pathlib import Path

# --- CLOUD ADJUSTMENTS ---
# Use the port assigned by the cloud provider, or default to 8080
PORT = int(os.environ.get("PORT", 8080)) 
YT_BASE = "https://a3soft.youtrack.cloud"
# Store data in the current folder so the cloud can access it
DATA_FILE = Path("timetracker_data.json") 

# ── HTML / CSS / JS app (embedded) ──────────────────────────────────────────
# (Keep your existing HTML string exactly as it is)
HTML = r"""<!DOCTYPE html>
<html lang="en">
... (PASTE YOUR FULL HTML STRING HERE) ...
</html>"""

# ── HTTP handler ──────────────────────────────────────────────────────────────
class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args): pass 

    def _body(self):
        n = int(self.headers.get('Content-Length', 0))
        return self.rfile.read(n) if n else b''

    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', len(body))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ('/', '/index.html'):
            body = HTML.encode()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', len(body))
            self.end_headers()
            self.wfile.write(body)
        elif self.path.startswith('/api/work-types'):
            import urllib.parse
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            token = qs.get('token', [''])[0]
            if not token:
                self._json(400, {'error': 'token required'}); return
            url = f"{YT_BASE}/api/admin/projects/FPA/timeTrackingSettings/workItemTypes?fields=name,id&$top=50"
            req = urllib.request.Request(url, headers={
                'Accept': 'application/json',
                'Authorization': f'Bearer {token}',
            })
            try:
                with urllib.request.urlopen(req, timeout=10) as r:
                    types = json.loads(r.read())
                items = [{'id': t['id'], 'name': t['name']} for t in types if t.get('name') and t.get('id')]
                self._json(200, {'types': items})
            except Exception as e:
                self._json(502, {'error': str(e)})

        elif self.path == '/api/load':
            try:
                data = json.loads(DATA_FILE.read_text()) if DATA_FILE.exists() else {}
            except Exception:
                data = {}
            self._json(200, data)
        else:
            self.send_response(404); self.end_headers()

    def do_POST(self):
        data = json.loads(self._body() or b'{}')
        if self.path == '/api/save':
            try:
                DATA_FILE.write_text(json.dumps(data, indent=2))
                self._json(200, {'ok': True})
            except Exception as e:
                self._json(500, {'error': str(e)})
        elif self.path == '/api/post-work-item':
            token    = data.get('token', '')
            task_num = data.get('taskNum', '')
            body     = data.get('body', {})
            url = f"{YT_BASE}/api/issues/FPA-{task_num}/timeTracking/workItems?fields=id"
            req = urllib.request.Request(
                url, data=json.dumps(body).encode(), method='POST',
                headers={
                    'Content-Type':  'application/json',
                    'Accept':        'application/json',
                    'Authorization': f'Bearer {token}',
                })
            try:
                with urllib.request.urlopen(req, timeout=15) as r:
                    r.read()
                self._json(200, {'ok': True})
            except Exception as e:
                self._json(502, {'error': str(e)})
        else:
            self.send_response(404); self.end_headers()

# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == '__main__':
    # Use 0.0.0.0 to allow external cloud connections
    server = http.server.HTTPServer(('0.0.0.0', PORT), Handler)
    print(f"✅ Server started on port {PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n👋 Stopped.")