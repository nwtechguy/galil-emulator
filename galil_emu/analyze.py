"""Extract Galil command transactions from HMI packet captures.

This turns a ``.pcapng`` file into an ordered list of
``(request, response)`` byte pairs, which the emulator's tests replay as
golden data. It also powers the ``analyze`` CLI subcommand.

Requires scapy. The captures are plain TCP (telnet, port 23); the HMI is the
client and the controller listens on port 23.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from scapy.all import IP, Raw, TCP, rdpcap

CONTROLLER_PORT = 23


@dataclass
class Transaction:
    request: bytes          # command sent by HMI (without the CR terminator)
    response: bytes         # controller bytes received before the next command


@dataclass
class CaptureSummary:
    path: str
    transaction_count: int
    mnemonic_counts: Counter                      # leading-letters -> count
    unique_requests: Counter                      # full command -> count
    representative: dict[str, tuple[bytes, bytes]] = field(default_factory=dict)


def extract_transactions(path: str) -> list[Transaction]:
    """Reconstruct request/response transactions from a capture file.

    Client bytes are reassembled across packets and split on ``\\r``; each
    command is paired with all controller bytes that arrive before the next
    command is sent.
    """
    packets = rdpcap(path)
    timeline: list[tuple[str, bytes]] = []
    for p in packets:
        if p.haslayer(TCP) and p.haslayer(Raw) and p.haslayer(IP):
            direction = "C2S" if p[TCP].dport == CONTROLLER_PORT else "S2C"
            timeline.append((direction, bytes(p[Raw].load)))

    txns: list[Transaction] = []
    pending: bytes | None = None
    response = bytearray()
    cbuf = bytearray()
    for direction, data in timeline:
        if direction == "C2S":
            cbuf += data
            while b"\r" in cbuf:
                line, _, rest = cbuf.partition(b"\r")
                cbuf = bytearray(rest)
                if pending is not None:
                    txns.append(Transaction(pending, bytes(response)))
                    response = bytearray()
                pending = bytes(line)
        else:
            response += data
    if pending is not None:
        txns.append(Transaction(pending, bytes(response)))
    return txns


def _mnemonic(request: bytes) -> str:
    letters = bytearray()
    for byte in request:
        c = chr(byte)
        if c.isalpha():
            letters.append(byte)
        else:
            break
    return letters.decode("ascii") or request.decode("latin1")


def _shape(request: bytes) -> str:
    r = request.decode("latin1")
    if "=?" in r:
        return "NAME=?"
    if "=" in r:
        return "NAME=<value>"
    return r.upper()


def summarize(path: str) -> CaptureSummary:
    """Produce a human-readable summary of the commands in a capture."""
    txns = extract_transactions(path)
    mnem: Counter = Counter()
    uniq: Counter = Counter()
    rep: dict[str, tuple[bytes, bytes]] = {}
    for t in txns:
        mnem[_mnemonic(t.request)] += 1
        uniq[t.request.decode("latin1")] += 1
        rep.setdefault(_shape(t.request), (t.request, t.response))
    return CaptureSummary(
        path=path,
        transaction_count=len(txns),
        mnemonic_counts=mnem,
        unique_requests=uniq,
        representative=rep,
    )
