#!/usr/bin/env python3
"""Monitor di laboratorio per la telemetria EWB1, solo LAN privata."""
import ipaddress
import math
import socket
import struct
import sys
import time
from collections import deque
from dataclasses import dataclass, field

WIRE = struct.Struct("<4sBBBBIQ21f")
PRIVATE = tuple(ipaddress.ip_network(n) for n in
                ("127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))

def private_ipv4(value):
    addr = ipaddress.IPv4Address(value.strip())
    if not any(addr in subnet for subnet in PRIVATE):
        raise ValueError("Usare un IPv4 esplicito, privato o loopback.")
    return str(addr)

def parse_packet(data):
    if len(data) != WIRE.size:
        raise ValueError("Dimensione")
    magic, version, peer, flags, reserved, seq, timestamp, *poses = WIRE.unpack(data)
    if magic != b"EWB1" or version != 1 or peer not in (1, 2) or flags & ~7 or reserved:
        raise ValueError("Header")
    if not all(math.isfinite(x) for x in poses):
        raise ValueError("Valori non finiti")
    for idx in range(3):
        if flags & (1 << idx):
            pose = poses[idx*7:idx*7+7]
            if any(abs(x) > 1000 for x in pose[:3]) or not .5 <= sum(x*x for x in pose[3:]) <= 1.5:
                raise ValueError("Posa non valida")
    return peer, flags, seq, timestamp

@dataclass
class Peer:
    allowed_ip: str
    endpoint: tuple | None = None
    last: float | None = None
    seq: int = 0
    flags: int = 0
    accepted: int = 0
    rejected: int = 0
    gaps: int = 0
    reconnects: int = 0
    times: deque = field(default_factory=lambda: deque(maxlen=1024))

    def receive(self, source, flags, seq, now):
        if source[0] != self.allowed_ip:
            self.rejected += 1
            return False
        active = self.last is not None and now - self.last <= 2
        if active:
            delta = (seq - self.seq) & 0xFFFFFFFF
            if source != self.endpoint or not 0 < delta < 0x80000000:
                self.rejected += 1
                return False
            self.gaps += delta - 1
        elif self.last is not None:
            self.reconnects += 1
            self.times.clear()
        self.endpoint, self.last, self.seq, self.flags = source, now, seq, flags
        self.accepted += 1
        self.times.append(now)
        return True

    def snapshot(self, now):
        while self.times and now-self.times[0] >= 2:
            self.times.popleft()
        active = self.last is not None and now - self.last <= 2
        rate = len(self.times)/2 if active else 0
        # I bit non rimangono validi quando il client smette di trasmettere.
        return active, rate, self.flags if active else 0

def self_test():
    assert WIRE.size == 104
    pose = (0., 1.65, 0., 0., 0., 0., 1.) * 3
    wire = WIRE.pack(b"EWB1", 1, 1, 7, 0, 0xFFFFFFFF, 100, *pose)
    assert parse_packet(wire) == (1, 7, 0xFFFFFFFF, 100)
    for malformed in (wire[:-1], wire+b"x", b"XXXX"+wire[4:],
                      WIRE.pack(b"EWB1", 1, 1, 7, 0, 1, 100, float("nan"), *pose[1:])):
        try:
            parse_packet(malformed)
        except ValueError:
            pass
        else:
            raise AssertionError("Pacchetto non valido accettato")
    for addr in ("0.0.0.0", "8.8.8.8", "255.255.255.255"):
        try:
            private_ipv4(addr)
        except ValueError:
            pass
        else:
            raise AssertionError("Indirizzo non ammesso")
    a = Peer("127.0.0.1")
    b = Peer("127.0.0.1")
    ep = ("127.0.0.1", 40001)
    ep2 = ("127.0.0.1", 40002)
    assert a.receive(ep, 7, 0xFFFFFFFF, 0)
    assert a.receive(ep, 7, 0, .1)
    assert not a.receive(ep, 7, 0, .2)
    assert not a.receive(ep2, 7, 1, .3)
    assert not a.receive(("192.168.1.1", 40001), 7, 1, .4)
    assert a.receive(ep, 1, 3, .5)
    assert a.gaps == 2 and a.rejected == 3
    assert b.receive(ep2, 7, 1, .5)
    assert b.accepted == 1
    assert a.snapshot(.6)[2] == 1
    assert a.snapshot(2.6) == (False, 0, 0)
    assert a.receive(ep2, 0, 1, 2.7)
    assert a.reconnects == 1
    print("PASS EWB1: formato, valori, allowlist, due visori, wrap, duplicati, perdita tracking, riconnessione.")
    return 0

def gui():
    import tkinter as tk
    from tkinter import ttk, messagebox
    root = tk.Tk()
    root.title("Earth Wings | Monitor Quest")
    root.geometry("740x440")
    root.minsize(680, 420)
    panel = ttk.Frame(root, padding=18)
    panel.pack(fill="both", expand=True)
    ttk.Label(panel, text="Monitor di telemetria Quest", font=("Segoe UI", 17, "bold")).pack(anchor="w")
    ttk.Label(panel, text="Solo diagnostica locale — nessuna comunicazione con la PS5.").pack(anchor="w", pady=(2,10))
    frm = ttk.Frame(panel)
    frm.pack(fill="x")
    fields = [("IP specifico del PC", "127.0.0.1"), ("IP del Quest 3", "127.0.0.1"),
              ("IP del Quest 3S", "127.0.0.1"), ("Porta UDP", "47779")]
    variables, inputs = [], []
    for i, (name, initial) in enumerate(fields):
        ttk.Label(frm, text=name).grid(row=i//2*2, column=i%2, sticky="w", padx=(0,12))
        var = tk.StringVar(value=initial)
        ent = ttk.Entry(frm, textvariable=var)
        ent.grid(row=i//2*2+1, column=i%2, sticky="ew", padx=(0,12), pady=(2,9))
        frm.columnconfigure(i%2, weight=1)
        variables.append(var)
        inputs.append(ent)
    line = ttk.Frame(panel)
    line.pack(fill="x", pady=6)
    status = tk.StringVar(value="Ricevitore fermo")
    buttons = ttk.Frame(line)
    buttons.pack(side="left")
    ttk.Label(line, textvariable=status).pack(side="right")
    table = ttk.Treeview(panel, columns=("stato","hz","testa","sin","des","ok","gap","scarto"),
                         show="tree headings", height=2)
    table.heading("#0", text="Visore")
    table.column("#0", width=85, stretch=True)
    for key, title, size in [("stato","Stato",80),("hz","Hz ~",55),("testa","Testa",65),
                             ("sin","SX",45),("des","DX",45),("ok","Ricevuti",70),
                             ("gap","Gap seq.",70),("scarto","Scartati",65)]:
        table.heading(key, text=title)
        table.column(key, width=size, anchor="center", stretch=True)
    table.insert("", "end", iid="1", text="Quest 3")
    table.insert("", "end", iid="2", text="Quest 3S")
    table.pack(fill="x", pady=(12,8))
    invalid_var = tk.StringVar(value="Pacchetti malformati: 0")
    ttk.Label(panel, textvariable=invalid_var).pack(anchor="w")
    ttk.Label(panel, text="Il protocollo non è cifrato: utilizzare esclusivamente una LAN fidata, senza inoltro porte.",
              wraplength=660).pack(anchor="w", pady=12)
    sock = None
    peers = []
    invalid = 0

    def stop():
        nonlocal sock
        if sock is not None:
            sock.close()
            sock = None
        status.set("Ricevitore fermo")
        for entry in inputs:
            entry.configure(state="normal")
        bstart.configure(state="normal")
        bstop.configure(state="disabled")
        for i in ("1", "2"):
            table.set(i, "stato", "Fermo")
            table.set(i, "hz", "0")
            for column in ("testa", "sin", "des"):
                table.set(i, column, "-")

    def start():
        nonlocal sock, peers, invalid
        candidate = None
        try:
            bindip, ip1, ip2 = [private_ipv4(v.get()) for v in variables[:3]]
            port = int(variables[3].get())
            if not 1 <= port <= 65535:
                raise ValueError("Porta UDP non valida.")
            if not messagebox.askokcancel("Avvio monitor", "Aprire un ricevitore UDP su questo indirizzo locale?\nNessun dato viene salvato."):
                return
            candidate = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            candidate.bind((bindip, port))
            candidate.setblocking(False)
            sock = candidate
            candidate = None
            peers = [Peer(ip1), Peer(ip2)]
            invalid = 0
            status.set(f"In ascolto: {bindip}:{port}")
            for entry in inputs:
                entry.configure(state="disabled")
            bstart.configure(state="disabled")
            bstop.configure(state="normal")
        except (OSError, ValueError) as error:
            if candidate is not None:
                candidate.close()
            messagebox.showerror("Impossibile avviare", str(error))

    def poll():
        nonlocal invalid
        if sock is not None:
            for _ in range(256):
                try:
                    data, src = sock.recvfrom(2048)
                except BlockingIOError:
                    break
                except OSError as error:
                    stop()
                    messagebox.showerror("Ricezione interrotta", str(error))
                    break
                try:
                    peer, flags, seq, _ = parse_packet(data)
                except ValueError:
                    invalid += 1
                    continue
                peers[peer-1].receive(src, flags, seq, time.monotonic())
            if sock is not None:
                now = time.monotonic()
                for i, peer in enumerate(peers, start=1):
                    active, rate, tracking = peer.snapshot(now)
                    table.item(str(i), values=("Connesso" if active else "Offline", f"{rate:.1f}",
                        *("OK" if tracking & bit else "-" for bit in (1, 2, 4)),
                        peer.accepted, peer.gaps, peer.rejected))
                invalid_var.set(f"Pacchetti malformati: {invalid}")
        root.after(100, poll)

    bstart = ttk.Button(buttons, text="Avvia ricevitore", command=start)
    bstart.pack(side="left", padx=(0, 6))
    bstop = ttk.Button(buttons, text="Ferma", command=stop, state="disabled")
    bstop.pack(side="left")
    root.protocol("WM_DELETE_WINDOW", lambda: (stop(), root.destroy()))
    poll()
    root.mainloop()

if __name__ == "__main__":
    if "--self-test" in sys.argv:
        raise SystemExit(self_test())
    gui()
