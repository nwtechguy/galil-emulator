from galil_emu.controller import Controller, DEFAULT_VARIABLES


def test_default_controller_seeds_nine_uv_variables():
    c = Controller()
    assert set(DEFAULT_VARIABLES) <= set(c.variables)
    assert len(DEFAULT_VARIABLES) == 9
    assert all(c.variables[n] == 0.0 for n in DEFAULT_VARIABLES)


def test_read_known_variable():
    c = Controller({"UV000": 7000.0})
    assert c.execute("UV000=?") == b" 7000.0000\r\n:"


def test_assignment_returns_bare_prompt_and_updates_state():
    c = Controller({"UV003": 0.0})
    assert c.execute("UV003=0.9500") == b":"
    assert c.execute("UV003=?") == b" 0.9500\r\n:"


def test_assignment_auto_defines_variable():
    c = Controller({})
    assert c.execute("UV007=1.0000") == b":"
    assert c.execute("UV007=?") == b" 1.0000\r\n:"


def test_tell_code_returns_error_register():
    assert Controller(error_code=0).execute("TC") == b" 0\r\n:"
    assert Controller(error_code=6).execute("TC") == b" 6\r\n:"


def test_reading_undefined_variable_is_error():
    c = Controller({})
    assert c.execute("UV999=?") == b"?"


def test_unknown_command_is_error():
    assert Controller().execute("ZZ") == b"?"


def test_bad_variable_name_is_error():
    assert Controller().execute("9bad=?") == b"?"


def test_empty_command_returns_prompt():
    assert Controller().execute("") == b":"


def test_execute_accepts_raw_bytes():
    c = Controller({"UV000": 0.0})
    assert c.execute(b"UV000=?") == b" 0.0000\r\n:"


def test_tc_is_case_insensitive():
    assert Controller(error_code=0).execute("tc") == b" 0\r\n:"
