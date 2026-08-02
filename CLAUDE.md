# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repository is

This repo has two parts: **evidence** (packet captures + Galil reference docs) and a **Python emulator** (`galil_emu`) reconstructed from that evidence. It reverse-engineers and compares how two HMIs (a working "oldHMI" and a "newHMI" that behaves differently) communicate with a **Galil DMC-2xxx Ethernet motion controller** that drives a string-winding/tensioning machine at Dusty Strings.

## Development

Python 3.12, managed with `uv`. The virtualenv is `.venv/` in the repo root.

```bash
uv pip install -e ".[dev]"          # install package + pytest into .venv
.venv/bin/python -m pytest -q       # run the full suite (incl. capture replay)
.venv/bin/python -m pytest tests/test_protocol.py::test_value_response_bytes  # single test

.venv/bin/python -m galil_emu serve --port 2300 -v   # run the emulator (23 needs root)
.venv/bin/python -m galil_emu analyze Wireshark/oldHMI-*.pcapng   # summarize a capture
```

The capture-replay tests skip automatically if scapy or the `.pcapng` files are absent, so the suite stays green without the (large, binary) captures.

## Emulator architecture (`galil_emu/`)

Layered so the protocol logic is pure and testable, with I/O and pcap parsing at the edges:

- `protocol.py` — **pure** wire primitives: number formatting (Galil default format = sign slot + `%.4f`), the `:`/`?` prompts, and `split_commands()` for framing on `\r`/`;`. No state, no I/O.
- `controller.py` — the **state model**: a `Controller` is a key/value store of named float user variables (seeded `UV000`–`UV008` = 0.0) plus a `TC` error-code register. `Controller.execute(cmd) -> bytes` is the single dispatch point; add new Galil commands here.
- `server.py` — asyncio TCP server; one shared `Controller` per process (like the real hardware, where every client sees the same registers).
- `analyze.py` — scapy-based `extract_transactions()` turns a capture into ordered `(request, response)` byte pairs; this is both the `analyze` CLI and the **golden data** the replay tests assert against.
- `__main__.py` — `serve` / `analyze` subcommands.

**The captures are the spec.** `tests/test_capture_replay.py` replays every transaction in both oldHMI captures and asserts the emulator's output matches byte-for-byte. When extending the emulator (e.g. to cover newHMI behavior), add the relevant capture to the replay list rather than hand-writing expected bytes.

### Observed protocol (oldHMI traces)

TCP telnet, port 23, strict one-command-at-a-time request/response. Only three command shapes appear:

| Request | Meaning | Response |
|---|---|---|
| `UVnnn=?` | interrogate user variable | ` <value>\r\n:` |
| `UVnnn=<value>` | assign user variable | `:` |
| `TC` | tell error code | ` <code>\r\n:` |

Invalid command → `?`. Values carry a leading sign slot (space for positive) and 4 decimals.

The central question the artifacts are gathered to answer: *what does the old HMI send to the Galil controller that the new HMI does not (or sends differently)?* — e.g. `Comparision.md` already shows cases where oldHMI writes a variable while newHMI only reads it (`0.9500` "Not sent - read").

## Repository layout

- `Comparision.md` — hand-built table comparing per-variable values sent by oldHMI vs newHMI (indexed as `UV 000`, `UV 001`, … — user variables read from / written to the Galil). This is the primary analysis output; expect to extend it as more captures are decoded.
- `Wireshark/*.pcapng` — Ethernet packet captures of HMI↔controller traffic. Filenames encode the test conditions: `{old,new}HMI`, string material (`Nylon`/`Steel`), the `-F` config, run number, and any transaction-timeout tuning (e.g. `run 3-100mS Transaction Timeout`). Compare an `oldHMI-*` capture against the matching `newHMI-*` capture for the same material.
- `docs/*.pdf` — Galil reference PDFs: the **DMC-2x00 User Manual** (`man_2xx0`) and the **Command Reference** (`com_2xx0`). Authoritative source for interpreting the protocol/commands seen in the captures.
- `docs/out/*.md` and `*.json` — text/structured conversions of those two PDFs (produced by docling). **Prefer these `.md` files for grepping command definitions** rather than opening the large PDFs or the 10–14 MB JSON files.
- `docs/Dusty-Strings/docs/out/*_artifacts/` — extracted page/image PNGs referenced by the converted markdown (see path caveat below).

## Working with the captures

- Decode captures with `galil_emu.analyze` (scapy-based), e.g. `python -m galil_emu analyze <file.pcapng>` or `analyze.extract_transactions(path)`. Wireshark CLI tools (`tshark`/`capinfos`) are **not** installed — don't assume they exist.
- The Galil DMC-2xxx protocol over Ethernet is ASCII command/response (variable assignments `x=5`, interrogation `x=?`, operands prefixed with `_`, `MG` to print). Correlate payloads against `docs/out/Galil command ref com_2xx0.md`.

## Conventions and caveats

- The filename is `Comparision.md` (misspelled). Match the existing spelling when referencing it; don't silently rename it.
- Image links inside `docs/out/*.md` point at `../Dusty-Strings/docs/out/..._artifacts/`, so the artifacts resolve through the nested `docs/Dusty-Strings/` directory — a docling output quirk, not a real duplicate tree. Leave the relative paths intact.
- When adding analysis, tie every claim back to a specific capture file (and ideally packet/frame) plus the relevant Galil command-reference entry, so findings are reproducible.
