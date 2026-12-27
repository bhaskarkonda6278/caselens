"""Settings, all read from environment variables so the container needs no config file."""

import os
from pathlib import Path

DB_PATH = Path(os.getenv("CASELENS_DB", "data/caselens.db"))
MODEL_DIR = Path(os.getenv("CASELENS_MODEL_DIR", "models/minilm"))

# Any OpenAI-compatible chat endpoint. With no key and no base URL, /ask returns passages only.
LLM_BASE_URL = os.getenv("CASELENS_LLM_BASE_URL", "")
LLM_API_KEY = os.getenv("CASELENS_LLM_API_KEY", "")
LLM_MODEL = os.getenv("CASELENS_LLM_MODEL", "")
LLM_TIMEOUT = float(os.getenv("CASELENS_LLM_TIMEOUT", "60"))

ASKS_PER_MINUTE = int(os.getenv("CASELENS_ASKS_PER_MINUTE", "3"))
ASKS_PER_DAY = int(os.getenv("CASELENS_ASKS_PER_DAY", "50"))
ALLOWED_HOSTS = [h for h in os.getenv("CASELENS_ALLOWED_HOSTS", "").split(",") if h]
