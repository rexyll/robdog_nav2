import pytest

from footprint_stream_core import FootprintStreamCore


def test_cold_start_is_not_ready():
    core = FootprintStreamCore()
    assert not core.is_ready(1.0)
    assert core.consecutive_valid_count == 0


def test_one_valid_message_is_not_ready():
    core = FootprintStreamCore()
    assert not core.update(True, 1.0)
    assert not core.is_ready(1.0)
    assert core.consecutive_valid_count == 1


def test_two_valid_messages_establish_readiness():
    core = FootprintStreamCore()
    assert not core.update(True, 1.0)
    assert core.update(True, 1.2)
    assert core.is_ready(1.2)


def test_invalid_message_revokes_readiness_immediately():
    core = FootprintStreamCore()
    core.update(True, 1.0)
    assert core.update(True, 1.2)

    assert not core.update(False, 1.3)
    assert not core.is_ready(1.3)
    assert core.consecutive_valid_count == 0


def test_recovery_requires_two_new_valid_messages():
    core = FootprintStreamCore()
    core.update(True, 1.0)
    core.update(True, 1.2)
    assert core.is_ready(1.2)

    assert not core.update(False, 1.3)
    assert not core.update(True, 1.4)
    assert core.update(True, 1.5)
    assert core.is_ready(1.5)


def test_timeout_revokes_readiness():
    core = FootprintStreamCore(timeout_sec=0.5)
    core.update(True, 1.0)
    core.update(True, 1.2)

    assert not core.is_ready(1.71)
    assert core.consecutive_valid_count == 0


def test_timeout_recovery_requires_two_messages():
    core = FootprintStreamCore(timeout_sec=0.5)
    core.update(True, 1.0)
    core.update(True, 1.2)
    assert not core.is_ready(1.8)

    assert not core.update(True, 1.9)
    assert core.update(True, 2.0)
    assert core.is_ready(2.0)


def test_time_reversal_revokes_readiness():
    core = FootprintStreamCore()
    core.update(True, 2.0)
    core.update(True, 2.2)

    assert not core.update(True, 2.1)
    assert not core.is_ready(2.2)
    assert core.consecutive_valid_count == 0


def test_invalid_boolean_like_value_fails_closed():
    core = FootprintStreamCore()
    assert not core.update(1, 1.0)
    assert not core.update("true", 1.1)
    assert core.consecutive_valid_count == 0


def test_custom_required_message_count():
    core = FootprintStreamCore(required_messages=3)
    assert not core.update(True, 1.0)
    assert not core.update(True, 1.1)
    assert core.update(True, 1.2)
    assert core.is_ready(1.2)


@pytest.mark.parametrize("count", [0, 1, -1, True, 2.5, "2"])
def test_invalid_required_message_count_rejected(count):
    with pytest.raises(ValueError):
        FootprintStreamCore(required_messages=count)
