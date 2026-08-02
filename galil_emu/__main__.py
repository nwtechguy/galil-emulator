"""Command-line entrypoint: ``galil-emu serve`` or ``galil-emu analyze``."""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys

from . import server


def _cmd_serve(args: argparse.Namespace) -> int:
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    try:
        asyncio.run(server.run(host=args.host, port=args.port))
    except KeyboardInterrupt:
        pass
    return 0


def _cmd_analyze(args: argparse.Namespace) -> int:
    # Imported lazily so `serve` doesn't require scapy to be importable.
    from . import analyze

    for path in args.captures:
        s = analyze.summarize(path)
        print("=" * 72)
        print(f"{s.path}: {s.transaction_count} transactions")
        print("  mnemonics:", ", ".join(f"{k}x{v}" for k, v in s.mnemonic_counts.most_common()))
        print("  command shapes seen:")
        for shape, (req, resp) in s.representative.items():
            print(f"    {shape:14} e.g. {req!r} -> {resp!r}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="galil-emu")
    sub = parser.add_subparsers(dest="command", required=True)

    p_serve = sub.add_parser("serve", help="run the emulator TCP server")
    p_serve.add_argument("--host", default="0.0.0.0")
    p_serve.add_argument("--port", type=int, default=2300, help="default 2300; use 23 to match hardware")
    p_serve.add_argument("-v", "--verbose", action="store_true", help="log every command/response")
    p_serve.set_defaults(func=_cmd_serve)

    p_an = sub.add_parser("analyze", help="summarize commands in capture files")
    p_an.add_argument("captures", nargs="+", help="paths to .pcapng files")
    p_an.set_defaults(func=_cmd_analyze)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
