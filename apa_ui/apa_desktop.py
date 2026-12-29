import socket
import subprocess
import sys
import time
from pathlib import Path

import webview

BASE = Path(__file__).resolve().parent
BRIDGE = BASE / "apa_bridge.py"
URL = "http://127.0.0.1:8765"

def port_open(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.4)
        return s.connect_ex((host, port)) == 0

proc = None
if not port_open("127.0.0.1", 8765):
    proc = subprocess.Popen(
        [sys.executable, str(BRIDGE)],
        cwd=str(BASE),
        creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
    )
    for _ in range(40):
        if port_open("127.0.0.1", 8765):
            break
        time.sleep(0.25)

try:
    webview.create_window("A.P.A — Voice OS", URL, width=1360, height=860, min_size=(960, 620))
    webview.start()
finally:
    if proc and proc.poll() is None:
        proc.terminate()
