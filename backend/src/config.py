"""应用配置。

所有配置项均可通过环境变量覆盖（字段名转大写，例如 ``TURN_LIMIT``）。
刻意将推理模型与向量模型抽离为独立配置，便于在不改代码的前提下切换供应商。
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """全局配置对象，进程内单例。"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ---- 数据库 ----
    database_url: str = "postgresql+asyncpg://postgres:mysecretpassword@localhost:5432/ecommerce"
    # 测试环境置 True 关闭连接池（NullPool），避免多事件循环复用 asyncpg 连接
    database_pool_disabled: bool = False

    # ---- 推理模型：DeepSeek ----
    deepseek_api_key: str = ""
    deepseek_model: str = "deepseek-v4-flash"
    deepseek_base_url: str = "https://api.deepseek.com"

    # ---- 向量模型：智谱 embedding-2 ----
    zhipuai_api_key: str = ""
    zhipuai_embedding_model: str = "embedding-2"
    embedding_dim: int = 1024

    # ---- 会话 ----
    turn_limit: int = 20

    # ---- 鉴权 ----
    jwt_secret_key: str = "dev-secret-change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60

    # ---- 检索 ----
    recommend_top_k: int = 5
    qa_top_k: int = 3
    # 推荐相似度过滤：保留相似度 >= max(min_similarity, top1 * similarity_ratio) 的商品
    recommend_min_similarity: float = 0.5
    recommend_similarity_ratio: float = 0.75


@lru_cache
def get_settings() -> Settings:
    """返回进程内缓存的配置单例。"""
    return Settings()
