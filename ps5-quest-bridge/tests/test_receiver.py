import re
import socket
import struct
import subprocess
import sys
import time
from pathlib import Path

def packet(peer, seq, *, flags=7, version=1, invalid_float=False, reserved=0):
    pose = (0., 1.65, 0., 0., 0., 0., 1.) * 3
    if invalid_float:
        pose = (float("nan"),) + pose[1:]
    return struct.pack("<4sBBBBIQ21f", b"EWB1", version, peer, flags, reserved, seq, 123, *pose)

assert len(packet(1, 0)) == 104
binary = Path(sys.argv[1]).resolve()
with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
proc = subprocess.Popen([str(binary), "--port", str(port), "--seconds", "3"],
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
try:
    ready = proc.stdout.readline().strip()
    assert ready == f"READY 127.0.0.1:{port}", ready
    target = ("127.0.0.1", port)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as a, socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as b:
        for sender, data in [
            (a, packet(1, 1)), (b, packet(2, 0xFFFFFFFF)),
            (a, packet(1, 2)), (b, packet(2, 0)),
            (a, packet(1, 2)), (a, packet(1, 1)),
            (b, packet(1, 3)), (a, packet(1, 3)),
            (b, packet(2, 1, flags=0)),
            (a, packet(1, 4, invalid_float=True)),
            (a, packet(3, 1)), (a, packet(1, 4, version=2)),
            (a, packet(1, 4, reserved=1)), (a, b"short"),
            (a, packet(1, 4) + b"x"),
        ]:
            sender.sendto(data, target)
            time.sleep(.015)
    output, errors = proc.communicate(timeout=6)
    assert proc.returncode == 0, errors
    assert "peer=1 accepted=3 rejected=3" in output, output
    assert "peer=2 accepted=3 rejected=0" in output, output
    assert "invalid=6" in output, output
    print(ready)
    print(output, end="")
    print("PASS: due flussi, wrap sequenza, duplicati, pacchetti fuori ordine, endpoint errato, perdita tracking e formato errato.")
finally:
    if proc.poll() is None:
        proc.kill()
        proc.wait()
