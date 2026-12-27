#!/usr/bin/env python3
"""Serve one file on 127.0.0.1 with an optional byte offset and length.

Usage: serve.py FILE PORT
GET /?skip=N&len=M  -> M bytes of FILE starting at byte N (defaults: 0 and the rest).
Used to push the disk image to the laptop through an SSH reverse tunnel.
"""
import http.server
import os
import sys
import urllib.parse

IMG = sys.argv[1]
PORT = int(sys.argv[2])


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        size = os.path.getsize(IMG)
        skip = int(query.get("skip", ["0"])[0])
        length = int(query.get("len", [str(size - skip)])[0])
        length = max(0, min(length, size - skip))
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(length))
        self.end_headers()
        with open(IMG, "rb") as f:
            f.seek(skip)
            left = length
            while left > 0:
                block = f.read(min(4 << 20, left))
                if not block:
                    break
                self.wfile.write(block)
                left -= len(block)


http.server.HTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
