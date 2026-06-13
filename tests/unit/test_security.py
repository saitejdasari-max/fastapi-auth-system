"""Unit tests for security utilities."""
import time
import pytest
from jose import JWTError

from app.core.security import (
    create_access_token,
    create_refresh_token,
    create_email_verification_token,
    create_password_reset_token,
    decode_token,
    hash_password,
    verify_password,
)


class TestPasswordHashing:
    def test_hash_is_not_plaintext(self):
        hashed = hash_password("MySecret@123")
        assert hashed != "MySecret@123"

    def test_verify_correct_password(self):
        hashed = hash_password("Correct@Pass1")
        assert verify_password("Correct@Pass1", hashed) is True

    def test_reject_wrong_password(self):
        hashed = hash_password("Correct@Pass1")
        assert verify_password("Wrong@Pass1", hashed) is False

    def test_different_hashes_same_password(self):
        h1 = hash_password("SamePass@1")
        h2 = hash_password("SamePass@1")
        assert h1 != h2  # bcrypt uses salt


class TestJWT:
    def test_access_token_round_trip(self):
        token = create_access_token("user-123", roles=["user"])
        payload = decode_token(token)
        assert payload["sub"] == "user-123"
        assert payload["type"] == "access"
        assert "user" in payload["roles"]

    def test_refresh_token_type(self):
        token = create_refresh_token("user-456")
        payload = decode_token(token)
        assert payload["type"] == "refresh"
        assert payload["sub"] == "user-456"

    def test_email_verification_token_type(self):
        token = create_email_verification_token("user-789")
        payload = decode_token(token)
        assert payload["type"] == "email_verify"

    def test_password_reset_token_type(self):
        token = create_password_reset_token("user-abc")
        payload = decode_token(token)
        assert payload["type"] == "password_reset"

    def test_each_token_has_unique_jti(self):
        t1 = create_access_token("user-1")
        t2 = create_access_token("user-1")
        p1, p2 = decode_token(t1), decode_token(t2)
        assert p1["jti"] != p2["jti"]

    def test_tampered_token_rejected(self):
        token = create_access_token("user-1")
        tampered = token[:-5] + "XXXXX"
        with pytest.raises(JWTError):
            decode_token(tampered)
