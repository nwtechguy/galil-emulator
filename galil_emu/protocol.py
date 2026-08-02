"""Galil DMC-2xxx serial/telnet protocol primitives.

Everything here is pure (no I/O, no state) so it can be unit-tested and reused
by both the live server and the capture-analysis tooling.

Protocol facts verified against the oldHMI captures and the Galil Command
Reference / User Manual (docs/out/*.md):

* Each command sent to the controller is terminated by a carriage return
  (``\\r``); a semicolon (``;``) is also a valid delimiter.
* After a *valid* command the controller returns a colon ``:`` ready-prompt;
  after an *invalid* command it returns a question mark ``?``
  (User Manual: "the controller returns a colon (:) ... or a question mark (?)
  if the instruction was not valid").
* Interrogation (``NAME=?``) and Tell-Code (``TC``) return a value line
  ``<value>\\r\\n`` *followed by* the ``:`` prompt.
* Numeric values use Galil's default format: a leading sign slot (space for
  positive, ``-`` for negative) and four decimal places, e.g. ``" 7000.0000"``,
  ``" 0.0120"``, ``" 44.0000"``. ``TC`` returns a plain signed integer.
"""

from __future__ import annotations

# Wire-level tokens.
PROMPT_OK = b":"        # valid command acknowledgement / ready prompt
PROMPT_ERR = b"?"       # invalid command
EOL = b"\r\n"           # terminator on a returned value line
TERMINATORS = (b"\r", b";")  # accepted command delimiters from the client


def format_value(value: float) -> str:
    """Format a float the way the controller does for an interrogated value.

    Uses the sign-space flag so positive numbers get a leading blank and
    negatives get ``-`` in the same column, then four decimals.

    >>> format_value(7000.0)
    ' 7000.0000'
    >>> format_value(0.012)
    ' 0.0120'
    >>> format_value(-1.5)
    '-1.5000'
    """
    return f"{value: .4f}"


def format_code(code: int) -> str:
    """Format an integer response (used by ``TC``) with the same sign slot.

    >>> format_code(0)
    ' 0'
    """
    return f"{code: d}"


def value_response(value: float) -> bytes:
    """Full byte response for an interrogated numeric value."""
    return format_value(value).encode("ascii") + EOL + PROMPT_OK


def code_response(code: int) -> bytes:
    """Full byte response for a ``TC`` integer code."""
    return format_code(code).encode("ascii") + EOL + PROMPT_OK


def split_commands(buffer: bytes) -> tuple[list[bytes], bytes]:
    """Split a raw byte buffer into complete commands plus any remainder.

    Commands are delimited by ``\\r`` or ``;``. A trailing ``\\n`` (from a
    ``\\r\\n`` pair) is swallowed. The remainder is whatever follows the last
    delimiter and has not yet been terminated.

    Returns ``(commands, leftover)``.
    """
    commands: list[bytes] = []
    start = 0
    i = 0
    while i < len(buffer):
        b = buffer[i : i + 1]
        if b in TERMINATORS:
            commands.append(buffer[start:i])
            i += 1
            # Absorb a paired newline so "\r\n" doesn't yield an empty command.
            if b == b"\r" and buffer[i : i + 1] == b"\n":
                i += 1
            start = i
        else:
            i += 1
    return commands, buffer[start:]


def normalize(command: bytes) -> str:
    """Decode and trim a raw command token for parsing.

    Galil ignores surrounding whitespace and is case-insensitive on the
    two-letter mnemonics; we upper-case only for dispatch, preserving the raw
    text elsewhere is unnecessary for this command set.
    """
    return command.decode("latin1").strip()
