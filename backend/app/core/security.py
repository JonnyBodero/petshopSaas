import secrets
import string
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from jwt import InvalidTokenError
from pwdlib import PasswordHash

_password_hash = PasswordHash.recommended()

_TEMP_PASSWORD_ALPHABET = string.ascii_letters + string.digits + "!@#$%&*"


class TokenError(Exception):
    """Token JWT ausente, expirado, adulterado ou com claims inválidas."""


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    if not plain_password or not password_hash:
        return False
    try:
        return bool(_password_hash.verify(plain_password, password_hash))
    except Exception:
        return False


def generate_temporary_password(length: int = 20) -> str:
    if length < 16:
        raise ValueError("Senha temporária deve ter pelo menos 16 caracteres.")
    required = [
        secrets.choice(string.ascii_uppercase),
        secrets.choice(string.ascii_lowercase),
        secrets.choice(string.digits),
        secrets.choice("!@#$%&*"),
    ]
    remaining = [secrets.choice(_TEMP_PASSWORD_ALPHABET) for _ in range(length - len(required))]
    characters = required + remaining
    secrets.SystemRandom().shuffle(characters)
    return "".join(characters)


def create_access_token(
    *,
    subject: str,
    tenant_id: str,
    role: str,
    secret: str,
    ttl_minutes: int = 60,
    now: datetime | None = None,
) -> str:
    if len(secret.encode("utf-8")) < 32:
        raise ValueError("JWT_SECRET deve ter pelo menos 32 bytes.")
    if ttl_minutes <= 0:
        raise ValueError("Validade do token deve ser positiva.")
    issued_at = ensure_utc_for_token(now or datetime.now(UTC))
    expires_at = issued_at + timedelta(minutes=ttl_minutes)
    payload: dict[str, Any] = {
        "sub": str(subject),
        "tenant_id": str(tenant_id),
        "role": role,
        "iat": int(issued_at.timestamp()),
        "exp": int(expires_at.timestamp()),
        "jti": uuid.uuid4().hex,
    }
    return jwt.encode(payload, secret, algorithm="HS256")


def ensure_utc_for_token(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def decode_access_token(token: str, secret: str) -> dict[str, Any]:
    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            options={"require": ["sub", "tenant_id", "role", "iat", "exp", "jti"]},
        )
    except InvalidTokenError as exc:
        raise TokenError("Token inválido ou expirado.") from exc
    if not isinstance(payload, dict):
        raise TokenError("Token inválido ou expirado.")
    for claim in ("sub", "tenant_id", "role", "jti"):
        value = payload.get(claim)
        if not isinstance(value, str) or not value:
            raise TokenError("Token inválido ou expirado.")
    if not isinstance(payload.get("iat"), int) or not isinstance(payload.get("exp"), int):
        raise TokenError("Token inválido ou expirado.")
    return payload
