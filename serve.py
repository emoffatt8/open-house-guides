import http.server, os, sys
os.chdir("/Users/ellenmoffatt/Library/Mobile Documents/com~apple~CloudDocs/File Generators — ABODEslc/Open This Weekend Website")
port = int(sys.argv[1]) if len(sys.argv) > 1 else 7432
http.server.test(http.server.SimpleHTTPRequestHandler, port=port)
