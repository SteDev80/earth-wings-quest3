# Carico sintetico locale: due visori a circa 60 pacchetti/s ciascuno.
import socket
import struct
import subprocess
import sys
import time
from pathlib import Path

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
proc = subprocess.Popen([str(Path(sys.argv[1]).resolve()), "--port", str(port), "--seconds", "4"],
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
try:
    ready = proc.stdout.readline().strip()
    assert ready == f"READY 127.0.0.1:{port}", ready
    target = ("127.0.0.1", port)
    pose = (0., 1.65, 0., 0., 0., 0., 1.) * 3
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as a, socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as b:
        start = time.monotonic()
        for seq in range(120):
            for peer, sender in [(1, a), (2, b)]:
                sender.sendto(struct.pack("<4sBBBBIQ21f", b"EWB1", 1, peer, 7, 0, seq, seq * 1000 // 60, *pose), target)
            time.sleep(max(0, start + (seq + 1) / 60 - time.monotonic()))
    out, err = proc.communicate(timeout=6)
    assert proc.returncode == 0, err
    assert "peer=1 accepted=120 rejected=0" in out, out
    assert "peer=2 accepted=120 rejected=0" in out, out
    assert "invalid=0" in out, out
    print(out, end="")
    print("PASS: 240/240 pacchetti sintetici ricevuti su loopback.")
finally:
    if proc.poll() is None:
        proc.kill()
        proc.wait()
