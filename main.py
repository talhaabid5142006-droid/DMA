import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import subprocess
import sys

# 1. A tiny web server just for Render's health check
class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-type', 'text/plain')
        self.end_headers()
        self.wfile.write(b"OK")

def run_web_server():
    port = int(os.getenv("PORT", 8080))
    server = HTTPServer(('0.0.0.0', port), HealthCheckHandler)
    server.serve_forever()

# Start the web server in the background
threading.Thread(target=run_web_server, daemon=True).start()

# 2. Run your bot normally
subprocess.run([sys.executable, "bot.py"])
