"""
山野智行 — 配置管理模块
"""
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent

ENV = os.getenv("SHANYE_ENV", "dev")
env_file = PROJECT_ROOT / f".env.{ENV}"
if env_file.exists():
    load_dotenv(env_file, override=True)


class Settings:
    ENV: str = ENV
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"
    SQL_ECHO: bool = os.getenv("SQL_ECHO", "false").lower() == "true"
    APP_HOST: str = os.getenv("APP_HOST", "0.0.0.0")
    APP_PORT: int = int(os.getenv("APP_PORT", "8000"))

    # MySQL
    MYSQL_HOST: str = os.getenv("MYSQL_HOST", "127.0.0.1")
    MYSQL_PORT: int = int(os.getenv("MYSQL_PORT", "3306"))
    MYSQL_USER: str = os.getenv("MYSQL_USER", "root")
    MYSQL_PASSWORD: str = os.getenv("MYSQL_PASS", "root")
    MYSQL_DATABASE: str = os.getenv("MYSQL_DB", "shanye_zhixing")

    @property
    def DATABASE_URL(self) -> str:
        return f"mysql+pymysql://{self.MYSQL_USER}:{self.MYSQL_PASSWORD}@{self.MYSQL_HOST}:{self.MYSQL_PORT}/{self.MYSQL_DATABASE}?charset=utf8mb4"

    # Redis
    REDIS_HOST: str = os.getenv("REDIS_HOST", "127.0.0.1")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", "6379"))
    REDIS_PASSWORD: str = os.getenv("REDIS_PASS", "[REDACTED]")
    REDIS_DB: int = int(os.getenv("REDIS_DB", "0"))

    @property
    def REDIS_URL(self) -> str:
        pwd = f":{self.REDIS_PASSWORD}@" if self.REDIS_PASSWORD else ""
        return f"redis://{pwd}{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"

    # Elasticsearch
    ES_HOST: str = os.getenv("ES_HOST", "127.0.0.1")
    ES_PORT: int = int(os.getenv("ES_PORT", "9200"))
    ES_USERNAME: str = os.getenv("ES_USER", "elastic")
    ES_PASSWORD: str = os.getenv("ES_PASS", "[REDACTED]")

    @property
    def ES_URL(self) -> str:
        return f"http://{self.ES_HOST}:{self.ES_PORT}"

    # Dify AI（已切换为 LangGraph，保留配置以便回切）
    DIFY_BASE_URL: str = os.getenv("DIFY_BASE_URL", "")
    DIFY_API_KEY: str = os.getenv("DIFY_API_KEY", "")

    # LangGraph / LLM
    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "langgraph")  # langgraph | dify
    LLM_BASE_URL: str = os.getenv("LLM_BASE_URL", "")
    LLM_API_KEY: str = os.getenv("LLM_API_KEY", "")
    LLM_MODEL: str = os.getenv("LLM_MODEL", "gpt-4o-mini")
    LLM_TEMPERATURE: float = float(os.getenv("LLM_TEMPERATURE", "0.7"))
    EMBEDDING_API_KEY: str = os.getenv("EMBEDDING_API_KEY", "")
    EMBEDDING_BASE_URL: str = os.getenv("EMBEDDING_BASE_URL", "")
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
    KNOWLEDGE_BASE_DIR: str = os.getenv("KNOWLEDGE_BASE_DIR", "knowledge_base")
    VECTOR_STORE_PATH: str = os.getenv("VECTOR_STORE_PATH", "data/vector_store")
    RAG_TOP_K: int = int(os.getenv("RAG_TOP_K", "4"))

    # AI 工具（高德地图 / Function-Calling）
    AMAP_API_KEY: str = os.getenv("AMAP_API_KEY", "")
    AMAP_HTTP_TIMEOUT: float = float(os.getenv("AMAP_HTTP_TIMEOUT", "6"))
    AI_TOOLS_ENABLED: bool = os.getenv("AI_TOOLS_ENABLED", "true").lower() == "true"
    AI_TOOL_MAX_ROUNDS: int = int(os.getenv("AI_TOOL_MAX_ROUNDS", "2"))

    # JWT
    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET", "change-me")
    JWT_ALGORITHM: str = os.getenv("JWT_ALGO", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("JWT_ACCESS_EXPIRE_MINUTES", "30"))
    REFRESH_TOKEN_EXPIRE_DAYS: int = int(os.getenv("JWT_REFRESH_EXPIRE_DAYS", "7"))

    # Alipay
    ALIPAY_APP_ID: str = os.getenv("ALIPAY_APP_ID", "")
    ALIPAY_PRIVATE_KEY_PATH: str = os.getenv("ALIPAY_APP_PRIVATE_KEY_PATH", "alipay/app_private_key.pem")
    ALIPAY_PUBLIC_KEY_PATH: str = os.getenv("ALIPAY_ALIPAY_PUBLIC_KEY_PATH", "alipay/alipay_public_key.pem")
    ALIPAY_NOTIFY_URL: str = os.getenv("ALIPAY_NOTIFY_URL", "")
    ALIPAY_RETURN_URL: str = os.getenv("ALIPAY_RETURN_URL", "")
    ALIPAY_GATEWAY: str = os.getenv("ALIPAY_GATEWAY", "https://openapi-sandbox.dl.alipaydev.com/gateway.do")
    ALIPAY_SIGN_TYPE: str = os.getenv("ALIPAY_SIGN_TYPE", "RSA2")

    # Aliyun phone/SMS verification
    ALIYUN_ACCESS_KEY_ID: str = os.getenv("ALIYUN_ACCESS_KEY_ID", "")
    ALIYUN_ACCESS_KEY_SECRET: str = os.getenv("ALIYUN_ACCESS_KEY_SECRET", "")
    ALIYUN_DYPNS_ENDPOINT: str = os.getenv("ALIYUN_DYPNS_ENDPOINT", "dypnsapi.aliyuncs.com")
    ALIYUN_SMS_SIGN_NAME: str = os.getenv("ALIYUN_SMS_SIGN_NAME", "")
    ALIYUN_SMS_SIGN_CANDIDATES: str = os.getenv("ALIYUN_SMS_SIGN_CANDIDATES", "")
    ALIYUN_SMS_TEMPLATE_CODE: str = os.getenv("ALIYUN_SMS_TEMPLATE_CODE", "100001")
    ALIYUN_SMS_SCHEME_NAME: str = os.getenv("ALIYUN_SMS_SCHEME_NAME", "")
    ALIYUN_SMS_MOCK: bool = os.getenv("ALIYUN_SMS_MOCK", "false").lower() == "true"
    SMS_VERIFY_REQUIRED: bool = os.getenv("SMS_VERIFY_REQUIRED", "true").lower() == "true"
    SMS_SEND_COOLDOWN_SECONDS: int = int(os.getenv("SMS_SEND_COOLDOWN_SECONDS", "60"))
    SMS_CODE_EXPIRE_SECONDS: int = int(os.getenv("SMS_CODE_EXPIRE_SECONDS", "300"))
    SMS_VERIFIED_TTL_SECONDS: int = int(os.getenv("SMS_VERIFIED_TTL_SECONDS", "600"))
    SMS_CODE_LENGTH: int = int(os.getenv("SMS_CODE_LENGTH", "6"))
    SMS_TEMPLATE_MINUTES: int = int(os.getenv("SMS_TEMPLATE_MINUTES", "5"))

    # Upload
    UPLOAD_MAX_SIZE_MB: int = int(os.getenv("UPLOAD_MAX_SIZE_MB", "10"))
    STATIC_DIR: str = os.getenv("STATIC_DIR", "static")

    # Frontend
    FRONTEND_URL: str = os.getenv("FRONTEND_URL", "http://localhost:5173")


settings = Settings()
