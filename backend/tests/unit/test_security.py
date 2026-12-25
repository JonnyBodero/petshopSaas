import string
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.security import (
    TokenError,
    create_access_token,
    decode_access_token,
    generate_temporary_password,
    hash_password,
    verify_password,
)

SECRET = "unit-test-secret-key-with-at-least-32-bytes-0001"


def test_hash_password_uses_argon2id_and_verify() -> None:
    password = "SenhaForte123!"
    hashed = hash_password(password)
    assert hashed.startswith("$argon2id$")
    assert password not in hashed
    assert verify_password(password, hashed) is True
    assert verify_password("OutraSenha123!", hashed) is False
    assert verify_password(password, hash_password(password)) is True


def test_hash_password_uses_unique_salt() -> None:
    first = hash_password("SenhaForte123!")
    second = hash_password("SenhaForte123!")
    assert first != second


def test_verify_password_rejects_invalid_hash_without_raising() -> None:
    assert verify_password("qualquer", "hash-invalido") is False
    assert verify_password("", hash_password("SenhaForte123!")) is False
    assert verify_password("qualquer", "") is False


def test_generate_temporary_password_is_strong_and_long() -> None:
    temporary = generate_temporary_password()
    assert len(temporary) >= 16
    assert len(temporary) == 20
    assert any(char in string.ascii_uppercase for char in temporary)
    assert any(char in string.ascii_lowercase for char in temporary)
    assert any(char in string.digits for char in temporary)
    assert any(char in "!@#$%&*" for char in temporary)
    assert generate_temporary_password() != temporary
    assert len(generate_temporary_password(16)) == 16


def test_generate_temporary_password_rejects_short_length() -> None:
    with pytest.raises(ValueError):
        generate_temporary_password(15)


def test_create_and_decode_access_token_with_required_claims() -> None:
    now = datetime.now(UTC).replace(microsecond=0)
    token = create_access_token(
        subject="11111111-1111-1111-1111-111111111111",
        tenant_id="22222222-2222-2222-2222-222222222222",
        role="admin",
        secret=SECRET,
        ttl_minutes=60,
        now=now,
    )
    header = jwt.get_unverified_header(token)
    assert header["alg"] == "HS256"
    payload = decode_access_token(token, SECRET)
    assert payload["sub"] == "11111111-1111-1111-1111-111111111111"
    assert payload["tenant_id"] == "22222222-2222-2222-2222-222222222222"
    assert payload["role"] == "admin"
    assert payload["iat"] == int(now.timestamp())
    assert payload["exp"] == int((now + timedelta(minutes=60)).timestamp())
    assert isinstance(payload["jti"], str) and len(payload["jti"]) >= 16


def test_create_access_token_validates_secret_and_ttl() -> None:
    with pytest.raises(ValueError):
        create_access_token(
            subject="u",
            tenant_id="t",
            role="admin",
            secret="curto",
        )
    with pytest.raises(ValueError):
        create_access_token(
            subject="u",
            tenant_id="t",
            role="admin",
            secret=SECRET,
            ttl_minutes=0,
        )


def test_decode_rejects_expired_token() -> None:
    token = create_access_token(
        subject="u",
        tenant_id="t",
        role="admin",
        secret=SECRET,
        ttl_minutes=60,
        now=datetime.now(UTC) - timedelta(hours=3),
    )
    with pytest.raises(TokenError):
        decode_access_token(token, SECRET)


def test_decode_rejects_tampered_token_and_wrong_secret() -> None:
    token = create_access_token(
        subject="u",
        tenant_id="t",
        role="admin",
        secret=SECRET,
    )
    tampered = token[:-1] + ("A" if token[-1] != "A" else "B")
    with pytest.raises(TokenError):
        decode_access_token(tampered, SECRET)
    with pytest.raises(TokenError):
        decode_access_token(token, "another-secret-key-with-at-least-32-bytes")


def test_decode_rejects_token_missing_required_claim() -> None:
    payload = {
        "sub": "u",
        "tenant_id": "t",
        "role": "admin",
        "iat": int(datetime.now(UTC).timestamp()),
        "exp": int((datetime.now(UTC) + timedelta(minutes=5)).timestamp()),
    }
    token = jwt.encode(payload, SECRET, algorithm="HS256")
    with pytest.raises(TokenError):
        decode_access_token(token, SECRET)


@pytest.mark.parametrize("token", ["", "abc", "a.b.c"])
def test_decode_rejects_malformed_tokens(token: str) -> None:
    with pytest.raises(TokenError):
        decode_access_token(token, SECRET)
