"""Stateful model of the Galil controller.

Scope is deliberately limited to the command vocabulary observed in the oldHMI
captures:

* ``NAME=?``      interrogate a user variable        -> ``" <value>\\r\\n:"``
* ``NAME=<num>``  assign a user variable             -> ``":"``
* ``TC``          tell error code                    -> ``" <code>\\r\\n:"``
* anything else / bad variable                       -> ``"?"``

The controller is a small key/value store of named floating-point user
variables (Dusty Strings uses ``UV000``..``UV008``) plus an error-code register
readable via ``TC``. New commands can be added by extending ``execute``.
"""

from __future__ import annotations

import re

from . import protocol

# Galil user-variable name: a letter followed by up to 7 letters/digits.
_VAR_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9]{0,7}$")

# The nine user variables the HMI polls. Seeded to 0.0 like a freshly-booted
# controller (matches the initial state of the oldHMI-Steel-F capture).
DEFAULT_VARIABLES = tuple(f"UV{n:03d}" for n in range(9))


class Controller:
    """In-memory Galil controller.

    Parameters
    ----------
    variables:
        Optional initial ``{name: value}`` map. Defaults to ``UV000``..``UV008``
        all set to ``0.0``.
    error_code:
        Initial value returned by ``TC``.
    """

    def __init__(
        self,
        variables: dict[str, float] | None = None,
        error_code: int = 0,
    ) -> None:
        if variables is None:
            variables = {name: 0.0 for name in DEFAULT_VARIABLES}
        self.variables: dict[str, float] = dict(variables)
        self.error_code = error_code

    # -- command execution ------------------------------------------------

    def execute(self, command: str | bytes) -> bytes:
        """Process one command string and return the exact reply bytes."""
        if isinstance(command, bytes):
            command = protocol.normalize(command)
        else:
            command = command.strip()

        # A bare carriage return just re-issues the ready prompt.
        if command == "":
            return protocol.PROMPT_OK

        if "=" in command:
            name, _, rhs = command.partition("=")
            name = name.strip()
            rhs = rhs.strip()
            if not _VAR_NAME.match(name):
                return protocol.PROMPT_ERR
            if rhs == "?":
                return self._read_variable(name)
            return self._assign_variable(name, rhs)

        # No '=' -> a mnemonic command. Only TC is implemented.
        if command.upper() == "TC":
            return protocol.code_response(self.error_code)

        return protocol.PROMPT_ERR

    # -- helpers ----------------------------------------------------------

    def _read_variable(self, name: str) -> bytes:
        if name not in self.variables:
            # Reading an undefined variable is an error on a real controller.
            self.error_code = 6  # "Number out of range" style; best-effort
            return protocol.PROMPT_ERR
        return protocol.value_response(self.variables[name])

    def _assign_variable(self, name: str, rhs: str) -> bytes:
        try:
            value = float(rhs)
        except ValueError:
            return protocol.PROMPT_ERR
        # Assignment auto-defines the variable, matching Galil behaviour.
        self.variables[name] = value
        return protocol.PROMPT_OK
