"""
W2Eat local dev server.
Reads OPENAI_API_KEY from .env and injects it into index.html at runtime.
"""
 
import os
import http.server
import socketserver
from pathlib import Path
from dotenv import load_dotenv
 
# Always resolve paths relative to this file's location
BASE_DIR = Path(__file__).parent.resolve()
 
load_dotenv(BASE_DIR / ".env")
 
API_KEY = os.getenv("OPENAI_API_KEY", "")
PORT = 8000
 
class W2EatHandler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/" or self.path == "/index.html":
            html = (BASE_DIR / "index.html").read_text()
            html = html.replace(
                "window.OPENAI_API_KEY || ''",
                f"'{API_KEY}'"
            )
            encoded = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)
        else:
            super().do_GET()
 
    def log_message(self, format, *args):
        print(f"  {args[0]} {args[1]}")
 
if __name__ == "__main__":
    if not API_KEY:
        print("WARNING: OPENAI_API_KEY not found in .env — app will not work!")
    else:
        print(f"  API key loaded ✓")
 
    print(f"\n  W2Eat running at http://localhost:{PORT}")
    print(f"  Press Ctrl+C to stop\n")
 
    os.chdir(BASE_DIR)
 
    with socketserver.TCPServer(("", PORT), W2EatHandler) as httpd:
        httpd.serve_forever()