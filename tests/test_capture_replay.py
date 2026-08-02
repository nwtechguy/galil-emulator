"""Golden tests: the emulator must reproduce the real captures byte-for-byte.

Two complementary checks:

1. ``test_formatter_matches_every_captured_value`` feeds every interrogation in
   the capture through the controller with its register set to the value the
   real controller returned, and asserts the emitted bytes match exactly. This
   exercises the number formatter against thousands of real values.

2. ``test_full_capture_replays_identically`` derives the controller's initial
   register state from the first read of each variable, then replays the entire
   command stream and asserts every response matches the capture. This proves
   read/write/TC semantics and ordering, not just formatting.

Both skip cleanly if scapy or the capture files are unavailable.
"""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("scapy")

from galil_emu import analyze  # noqa: E402
from galil_emu.controller import Controller  # noqa: E402

CAPTURES = [
    Path(__file__).resolve().parents[1] / "Wireshark" / "oldHMI-Nylon-F.pcapng",
    Path(__file__).resolve().parents[1] / "Wireshark" / "oldHMI-Steel-F.pcapng",
]

AVAILABLE = [p for p in CAPTURES if p.exists()]
skip_if_missing = pytest.mark.skipif(
    not AVAILABLE, reason="oldHMI capture files not present"
)


def _parse_read(request: bytes) -> str | None:
    """Return the variable name for a ``NAME=?`` request, else None."""
    r = request.decode("latin1")
    if r.endswith("=?"):
        return r[:-2].strip()
    return None


@skip_if_missing
@pytest.mark.parametrize("path", AVAILABLE, ids=lambda p: p.name)
def test_formatter_matches_every_captured_value(path):
    txns = analyze.extract_transactions(str(path))
    checked = 0
    for t in txns:
        name = _parse_read(t.request)
        if name is None:
            continue  # writes/TC handled in the replay test
        # The captured response is " <value>\r\n:"; recover the number.
        value = float(t.response.split(b"\r\n")[0])
        c = Controller({name: value})
        assert c.execute(t.request) == t.response, t.request
        checked += 1
    assert checked > 0


@skip_if_missing
@pytest.mark.parametrize("path", AVAILABLE, ids=lambda p: p.name)
def test_full_capture_replays_identically(path):
    txns = analyze.extract_transactions(str(path))

    # Seed initial state from the first read of each variable and the first TC.
    initial: dict[str, float] = {}
    initial_code = 0
    for t in txns:
        name = _parse_read(t.request)
        if name is not None and name not in initial:
            initial[name] = float(t.response.split(b"\r\n")[0])
        elif t.request.upper() == b"TC" and not initial:
            initial_code = int(t.response.split(b"\r\n")[0])

    controller = Controller(dict(initial), error_code=initial_code)

    for t in txns:
        assert controller.execute(t.request) == t.response, t.request
