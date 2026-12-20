#!/usr/bin/env python3
"""Serve the benchmark app on a free local port. Usage: python3 benchmark/app/serve.py [port]"""
import functools, http.server, os, sys
d = os.path.dirname(os.path.abspath(__file__))
srv = http.server.ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1]) if len(sys.argv) > 1 else 0),
                                      functools.partial(http.server.SimpleHTTPRequestHandler, directory=d))
print("http://127.0.0.1:%d/" % srv.server_port, flush=True); srv.serve_forever()
