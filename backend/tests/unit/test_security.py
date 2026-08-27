"""安全模块单元测试：密码哈希与 JWT。"""

from src.services.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_hash_and_verify() -> None:
    hashed = hash_password("demo1234")
    assert hashed != "demo1234"
    assert verify_password("demo1234", hashed)
    assert not verify_password("wrong-password", hashed)


def test_hash_handles_long_chinese_password() -> None:
    # bcrypt 72 字节限制：长中文密码经 sha256 摘要后应正常工作
    password = "这是一个很长的中文密码" * 10
    hashed = hash_password(password)
    assert verify_password(password, hashed)


def test_jwt_roundtrip() -> None:
    uid = "123e4567-e89b-12d3-a456-426614174000"
    token = create_access_token(uid)
    assert decode_access_token(token) == uid


def test_jwt_invalid_token() -> None:
    assert decode_access_token("not-a-jwt") is None
