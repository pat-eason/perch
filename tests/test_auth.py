import stat

from perch.web.auth import LoginLimiter, SessionSigner, hash_password, load_secret_key, verify_password


def test_password_hash_round_trip():
    stored = hash_password("perchPassword")
    assert stored.startswith("scrypt$")
    assert verify_password("perchPassword", stored)
    assert not verify_password("perchpassword", stored)
    assert not verify_password("x", "not a hash")


def test_session_tokens():
    signer = SessionSigner(b"k" * 32, max_age_s=100)
    token = signer.sign("perchAdmin", 7, now=1000)
    assert signer.verify(token, now=1050) == ("perchAdmin", 7)
    assert signer.verify(token, now=1101) is None  # expired
    payload, mac = token.rsplit(".", 1)
    assert signer.verify(payload + "." + mac[::-1], now=1050) is None  # tampered
    assert SessionSigner(b"x" * 32).verify(token, now=1050) is None  # other key
    assert signer.verify(None) is None


def test_login_limiter():
    limiter = LoginLimiter(max_failures=3, window_s=60)
    for i in range(3):
        assert limiter.allowed("1.2.3.4", now=100 + i)
        limiter.record_failure("1.2.3.4", now=100 + i)
    assert not limiter.allowed("1.2.3.4", now=110)
    assert limiter.allowed("5.6.7.8", now=110)
    assert limiter.allowed("1.2.3.4", now=170)  # window passed


def test_secret_key_is_created_once_and_private(tmp_path):
    key = load_secret_key(tmp_path)
    assert len(key) == 32
    assert load_secret_key(tmp_path) == key
    assert stat.S_IMODE((tmp_path / "secret.key").stat().st_mode) == 0o600
