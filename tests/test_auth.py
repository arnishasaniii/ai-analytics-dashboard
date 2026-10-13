from core import auth


def test_correct_password_unlocks():
    state = {}
    assert auth.register_attempt(state, "s3cret", "s3cret", now=0) == "ok"
    assert state["auth_ok"] is True


def test_lockout_after_repeated_failures():
    state = {}
    for i in range(auth.FREE_ATTEMPTS - 1):
        assert auth.register_attempt(state, "bad", "s3cret", now=0) == "wrong"
        assert auth.seconds_remaining(state, now=0) == 0
    assert auth.register_attempt(state, "bad", "s3cret", now=0) == "wrong"
    assert auth.seconds_remaining(state, now=0) == auth.BASE_LOCKOUT_SECONDS
    # even the right password is refused while locked
    assert auth.register_attempt(state, "s3cret", "s3cret", now=10) == "locked"
    assert auth.register_attempt(state, "s3cret", "s3cret", now=31) == "ok"


def test_lockout_grows_and_is_capped():
    assert auth.lockout_seconds(auth.FREE_ATTEMPTS + 1) == 2 * auth.BASE_LOCKOUT_SECONDS
    assert auth.lockout_seconds(50) == auth.MAX_LOCKOUT_SECONDS
