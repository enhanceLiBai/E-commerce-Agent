"""密码哈希与 JWT 工具。

密码哈希直接使用 bcrypt 库（不经过 passlib，规避 passlib 1.7 与 bcrypt>=4 的兼容问题）。
bcrypt 原生有 72 字节上限，故先对密码做 sha256 摘要再交给 bcrypt，以支持任意长度（含中文）密码。
"""

import base64
import hashlib
from datetime import datetime, timedelta, timezone

import bcrypt
from jose import JWTError, jwt

from ..config import get_settings

settings = get_settings()


def _prehash(password: str) -> bytes:
    """sha256 摘要后 base64，规避 bcrypt 72 字节限制，同时保持输入空间均匀。"""
    digest = hashlib.sha256(password.encode("utf-8")).digest()
    return base64.b64encode(digest)


def hash_password(password: str) -> str:
    """返回 bcrypt 哈希字符串（含 salt）。"""
    return bcrypt.hashpw(_prehash(password), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    """校验明文密码是否匹配哈希；哈希格式非法时返回 False 而非抛异常。"""
    try:
        return bcrypt.checkpw(_prehash(password), hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def create_access_token(user_id: str) -> str:
    """签发 JWT，sub 为用户 UUID，含过期时间。"""
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    payload = {"sub": str(user_id), "exp": expire}
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> str | None:
    """解析 JWT，返回 sub（用户 UUID 字符串）；无效/过期返回 None。"""
    try:
        payload = jwt.decode(
            token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
        )
    except JWTError:
        return None
    return payload.get("sub")
