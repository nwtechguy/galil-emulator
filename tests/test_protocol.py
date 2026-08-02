from galil_emu import protocol


def test_format_value_matches_galil_default_format():
    # Values pulled verbatim from the oldHMI captures.
    assert protocol.format_value(7000.0) == " 7000.0000"
    assert protocol.format_value(0.012) == " 0.0120"
    assert protocol.format_value(44.0) == " 44.0000"
    assert protocol.format_value(0.0) == " 0.0000"


def test_format_value_negative_uses_sign_slot():
    assert protocol.format_value(-1.5) == "-1.5000"


def test_format_code_is_signed_integer():
    assert protocol.format_code(0) == " 0"
    assert protocol.format_code(-6) == "-6"


def test_value_response_bytes():
    assert protocol.value_response(7000.0) == b" 7000.0000\r\n:"


def test_code_response_bytes():
    assert protocol.code_response(0) == b" 0\r\n:"


def test_split_commands_on_cr():
    cmds, leftover = protocol.split_commands(b"UV000=?\rUV001=?\r")
    assert cmds == [b"UV000=?", b"UV001=?"]
    assert leftover == b""


def test_split_commands_keeps_partial_remainder():
    cmds, leftover = protocol.split_commands(b"UV000=?\rUV0")
    assert cmds == [b"UV000=?"]
    assert leftover == b"UV0"


def test_split_commands_absorbs_crlf():
    cmds, leftover = protocol.split_commands(b"TC\r\n")
    assert cmds == [b"TC"]
    assert leftover == b""


def test_split_commands_semicolon_delimiter():
    cmds, _ = protocol.split_commands(b"UV000=?;TC\r")
    assert cmds == [b"UV000=?", b"TC"]
