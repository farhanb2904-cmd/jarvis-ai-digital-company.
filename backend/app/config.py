import os
from dotenv import load_dotenv
load_dotenv()

def env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    return default if value is None else value.strip().lower() in {"1", "true", "yes", "on"}

APP_NAME = os.getenv("APP_NAME", "JARVIS AI Digital Company")
DATABASE_PATH = os.getenv("DATABASE_PATH", "./jarvis.db")
CORS_ORIGINS = [x.strip() for x in os.getenv("CORS_ORIGINS", "*").split(",") if x.strip()]
ALLOW_PAID_MODELS = env_bool("ALLOW_PAID_MODELS", False)
BACKEND_PUBLIC_URL = os.getenv("BACKEND_PUBLIC_URL", "")
API_ACCESS_KEY = os.getenv("API_ACCESS_KEY", "").strip()
