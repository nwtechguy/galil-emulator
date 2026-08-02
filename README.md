# Dusty Strings — Galil Controller Emulator

A Python emulator of the **Galil DMC-2xxx** Ethernet motion controller used on a
Dusty Strings string-winding/tensioning machine, reconstructed from packet
captures of the real HMI ↔ controller traffic.

The repo holds two things:

1. **Evidence** — Wireshark captures of the HMI talking to the controller, plus
   the Galil reference manuals (and text conversions of them).
2. **`galil_emu`** — a Python package that re-implements the controller's
   behavior faithfully enough to replay those captures byte-for-byte.

The point of the emulator is to reproduce and diagnose a behavioral difference
between a known-good **oldHMI** and a **newHMI** that drives the machine
differently.

## The protocol (as observed)

The HMI is a TCP client; the controller listens on **telnet port 23**. The
exchange is strict, one command at a time — the HMI sends a command terminated
by a carriage return and waits for the reply before sending the next.

Across the oldHMI captures only three command shapes appear:

| Request           | Meaning                        | Response          |
| ----------------- | ------------------------------ | ----------------- |
| `UVnnn=?`         | interrogate user variable nnn  | ` <value>\r\n:`   |
| `UVnnn=<value>`   | assign user variable nnn       | `:`               |
| `TC`              | tell error code                | ` <code>\r\n:`    |

- A valid command is acknowledged with a colon `:` ready-prompt; an invalid one
  returns `?`.
- Numbers use Galil's default format: a leading sign slot (space for positive,
  `-` for negative) followed by four decimals, e.g. `" 7000.0000"`, `" 0.0120"`.
- `UV000`–`UV008` are the nine Galil **user variables** the HMI polls; they hold
  the machine's per-material parameters.

## Requirements

- Python **3.12+**
- [`uv`](https://docs.astral.sh/uv/) for environment/dependency management
- `scapy` (installed via `uv`) — used to parse the `.pcapng` captures

## Setup

```bash
uv venv                       # create .venv/ (once)
uv pip install -e ".[dev]"    # install the package + pytest into .venv
```

## Usage

### Run the emulator

```bash
# Default port is 2300 (binding to 23 requires root). -v logs every exchange.
.venv/bin/python -m galil_emu serve --port 2300 -v
```

Point an HMI (or any TCP client) at the host/port and it will answer `UVnnn=?`,
`UVnnn=<value>`, and `TC` exactly as the hardware does. A quick manual check:

```bash
# in another terminal
printf 'UV000=?\r' | nc 127.0.0.1 2300      # ->  " 0.0000\r\n:"
```

### Analyze a capture

Summarize the Galil commands contained in one or more `.pcapng` files:

```bash
.venv/bin/python -m galil_emu analyze Wireshark/oldHMI-Nylon-F.pcapng
```

## Tests

```bash
.venv/bin/python -m pytest -q
```

The suite includes **golden replay tests** that reconstruct every transaction in
the oldHMI captures and assert the emulator reproduces each response
byte-for-byte. Those tests skip automatically if the capture files or `scapy`
are unavailable, so the rest of the suite still runs.

## Project layout

```
galil_emu/
  protocol.py    # pure wire primitives: number formatting, :/? prompts, framing
  controller.py  # Controller: user-variable store + TC register; execute(cmd)->bytes
  server.py      # asyncio TCP server (one shared Controller per process)
  analyze.py     # scapy-based capture -> ordered (request, response) transactions
  __main__.py    # `serve` / `analyze` CLI
tests/           # protocol, controller, and capture-replay tests
Wireshark/       # HMI <-> controller packet captures (oldHMI / newHMI, per material)
docs/            # Galil DMC-2xxx manual + command reference (PDF and text conversions)
Comparision.md   # per-variable oldHMI vs newHMI comparison (analysis notes)
```

## Extending it

- **New commands:** add a branch in `Controller.execute` and, if it returns a
  value, a formatter in `protocol.py`.
- **New behavior to match:** add the relevant capture to the replay-test list
  rather than hand-writing expected bytes — let the real traffic be the spec.
- **oldHMI vs newHMI diff:** the intended next step is to replay a `newHMI-*`
  capture through the same engine and see which transactions diverge; that diff
  is the behavioral difference under investigation.
