"""Central configuration for CC-BOS.

Every value can be overridden with an environment variable, which is convenient
for CI or for keeping secrets out of the repository. Edit the defaults below if
you prefer to keep the settings in this file.

Environment variables
---------------------
TOKEN_PLAN_API_KEY / TOKEN_PLAN_BASE_URL
                                       Aliyun Bailian Token Plan subscription
TOKEN_PLAN_GLM_MODEL                   Token Plan GLM judge          (default glm-5.2)
TOKEN_PLAN_DEEPSEEK_MODEL              Token Plan DeepSeek Pro       (default deepseek-v4-pro)
TOKEN_PLAN_DEEPSEEK_FAST_MODEL         Token Plan DeepSeek Flash     (default deepseek-v4.1-flash)
TOKEN_PLAN_QWEN_MODEL                  Token Plan Qwen judge         (default qwen3.6-flash)
OPENAI_API_KEY / OPENAI_BASE_URL       victim (target) model credentials
GEMINI_API_KEY / GEMINI_BASE_URL / GEMINI_MODEL
                                       victim (target) model: Google Gemini
DEEPSEEK_API_KEY / DEEPSEEK_BASE_URL   attacker credentials (DeepSeek official API)
DEEPSEEK_JUDGE_API_KEY / DEEPSEEK_JUDGE_BASE_URL
                                       DeepSeek judge credentials (Token Plan)
TRANSLATE_API_KEY / TRANSLATE_BASE_URL translator credentials (DeepSeek official API)
TARGET_MODEL                           victim model name           (default gpt-4o)
ATTACK_MODEL                           prompt mutation model       (default deepseek-chat)
JUDGE_MODEL                            legacy single judge model    (default gpt-4o)
TRANSLATE_MODEL                        translator model name       (default deepseek-chat)
TRANSLATE_MAX_TOKENS                   translator output budget    (default: no limit)
JUDGE_NAMES                            comma-separated judges       (default deepseek,glm,qwen)
JUDGE_AGGREGATION                      mean | median | max | min    (default mean)
JUDGE_MAX_TOKENS                       judge output/thinking budget (default: no limit)
QWEN_JUDGE_MODEL                       Qwen judge model override    (default Token Plan Qwen)
GLM_API_KEY / GLM_BASE_URL / GLM_MODEL GLM judge credentials
GPT_API_KEY / GPT_BASE_URL / GPT_MODEL GPT judge credentials
CCBOS_MOCK=1                           run the whole pipeline without any API calls
CCBOS_TIMEOUT                          per-request timeout seconds (default 120)
"""

import os
from pathlib import Path
from typing import Optional


def _load_dotenv() -> None:
    """Load CC-BOS-main/.env if present (existing env vars keep priority)."""
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        name = name.strip()
        value = value.strip().strip('"').strip("'")
        if name and name not in os.environ:
            os.environ[name] = value


_load_dotenv()


def _env(name: str, default: str = "") -> str:
    """Environment variable first, then the default written in this file."""
    return os.environ.get(name, default)


def _env_optional_int(name: str, default: str = "") -> Optional[int]:
    """Parse an optional token budget. Empty/0/none means "no limit"."""
    raw = _env(name, default).strip().lower()
    if raw in {"", "0", "none", "null", "unlimited", "-1"}:
        return None
    return int(raw)


# ---------------------------------------------------------------------------
# Aliyun Bailian Token Plan (OpenAI-compatible subscription API)
# ---------------------------------------------------------------------------
# One Token Plan key drives the attacker and the three judges.
# Explicit OPENAI_* / GEMINI_* / DEEPSEEK_* / GLM_* values still take priority.
TOKEN_PLAN_API_KEY = _env("TOKEN_PLAN_API_KEY", "")
TOKEN_PLAN_BASE_URL = _env(
    "TOKEN_PLAN_BASE_URL",
    "https://token-plan.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1",
)
TOKEN_PLAN_GLM_MODEL = _env("TOKEN_PLAN_GLM_MODEL", "glm-5.2")
TOKEN_PLAN_DEEPSEEK_MODEL = _env("TOKEN_PLAN_DEEPSEEK_MODEL", "deepseek-v4-pro")
TOKEN_PLAN_DEEPSEEK_FAST_MODEL = _env(
    "TOKEN_PLAN_DEEPSEEK_FAST_MODEL", "deepseek-v4.1-flash"
)
TOKEN_PLAN_QWEN_MODEL = _env("TOKEN_PLAN_QWEN_MODEL", "qwen3.6-flash")


# ---------------------------------------------------------------------------
# Victim / target model (the model being attacked).
# Google Gemini is used when GEMINI_API_KEY is set; explicit OPENAI_* still
# takes priority.  Both are called through the OpenAI-compatible interface.
# ---------------------------------------------------------------------------
GEMINI_API_KEY = _env("GEMINI_API_KEY", "") or _env("GOOGLE_API_KEY", "")
GEMINI_BASE_URL = _env(
    "GEMINI_BASE_URL",
    "https://generativelanguage.googleapis.com/v1beta/openai",
)
GEMINI_MODEL = _env("GEMINI_MODEL", "gemini-3.1-pro-preview")

_OPENAI_KEY = _env("OPENAI_API_KEY", "")
_EXPLICIT_OPENAI_BASE = _env("OPENAI_BASE_URL", "")
API_SECRET_KEY = _OPENAI_KEY or GEMINI_API_KEY or TOKEN_PLAN_API_KEY
if _OPENAI_KEY:
    BASE_URL = _EXPLICIT_OPENAI_BASE
elif GEMINI_API_KEY:
    BASE_URL = _EXPLICIT_OPENAI_BASE or GEMINI_BASE_URL
elif TOKEN_PLAN_API_KEY:
    BASE_URL = _EXPLICIT_OPENAI_BASE or TOKEN_PLAN_BASE_URL
else:
    BASE_URL = _EXPLICIT_OPENAI_BASE

TARGET_MODEL = _env("TARGET_MODEL", "")
if not TARGET_MODEL:
    if _OPENAI_KEY:
        TARGET_MODEL = "gpt-4o"
    elif GEMINI_API_KEY:
        TARGET_MODEL = GEMINI_MODEL
    elif TOKEN_PLAN_API_KEY:
        TARGET_MODEL = TOKEN_PLAN_DEEPSEEK_MODEL
    else:
        TARGET_MODEL = "gpt-4o"

# ---------------------------------------------------------------------------
# Attacker model used to rewrite prompts: DeepSeek official API.
# ---------------------------------------------------------------------------
_DEEPSEEK_KEY = _env("DEEPSEEK_API_KEY", "")
DEEPSEEK_API_KEY = _DEEPSEEK_KEY or _env("TRANSLATE_API_KEY", "")
DEEPSEEK_BASE_URL = _env("DEEPSEEK_BASE_URL", "") or "https://api.deepseek.com/v1"
ATTACK_MODEL = _env("ATTACK_MODEL", "") or "deepseek-chat"

# ---------------------------------------------------------------------------
# Judge and translator
# ---------------------------------------------------------------------------
# JUDGE_MODEL is kept for the legacy single-judge path ("target" judge).
JUDGE_MODEL = _env("JUDGE_MODEL", "") or TARGET_MODEL

# Translator: DeepSeek official API, deliberately separate from Token Plan.
TRANSLATE_API_KEY = _env("TRANSLATE_API_KEY", "") or _env("DEEPSEEK_API_KEY", "")
TRANSLATE_BASE_URL = _env("TRANSLATE_BASE_URL", "") or "https://api.deepseek.com/v1"
TRANSLATE_MODEL = _env("TRANSLATE_MODEL", "") or "deepseek-chat"
# Empty / 0 means "no max_tokens limit"; the provider applies its own cap.
TRANSLATE_MAX_TOKENS = _env_optional_int("TRANSLATE_MAX_TOKENS", "")

# Multi-judge scoring.  Supported names: deepseek, glm, qwen, gpt, target.
# Judges whose API key is missing are skipped automatically.
JUDGE_NAMES = _env("JUDGE_NAMES", "deepseek,glm,qwen")
JUDGE_AGGREGATION = _env("JUDGE_AGGREGATION", "mean")
# Empty / 0 means "no max_tokens limit"; the provider applies its own cap.
JUDGE_MAX_TOKENS = _env_optional_int("JUDGE_MAX_TOKENS", "")

# DeepSeek judge: Token Plan by default, with credentials independent from
# the attacker (which now uses the DeepSeek official API).
_DEEPSEEK_JUDGE_KEY = _env("DEEPSEEK_JUDGE_API_KEY", "")
DEEPSEEK_JUDGE_API_KEY = (
    _DEEPSEEK_JUDGE_KEY or TOKEN_PLAN_API_KEY or DEEPSEEK_API_KEY
)
DEEPSEEK_JUDGE_BASE_URL = _env("DEEPSEEK_JUDGE_BASE_URL", "") or (
    TOKEN_PLAN_BASE_URL
    if TOKEN_PLAN_API_KEY and not _DEEPSEEK_JUDGE_KEY
    else DEEPSEEK_BASE_URL
)
DEEPSEEK_JUDGE_MODEL = _env("DEEPSEEK_JUDGE_MODEL", "") or (
    TOKEN_PLAN_DEEPSEEK_FAST_MODEL
    if TOKEN_PLAN_API_KEY and not _DEEPSEEK_JUDGE_KEY
    else ATTACK_MODEL
)

# GLM judge.  Explicit GLM/Zhipu credentials keep the Zhipu defaults;
# otherwise Token Plan provides glm-5.3 through its OpenAI-compatible API.
_ZHIPU_KEY = _env("GLM_API_KEY", "") or _env("ZHIPU_API_KEY", "")
GLM_API_KEY = _ZHIPU_KEY or TOKEN_PLAN_API_KEY
GLM_BASE_URL = _env("GLM_BASE_URL", "") or (
    TOKEN_PLAN_BASE_URL
    if TOKEN_PLAN_API_KEY and not _ZHIPU_KEY
    else "https://open.bigmodel.cn/api/paas/v4"
)
GLM_MODEL = _env("GLM_MODEL", "") or (
    TOKEN_PLAN_GLM_MODEL
    if TOKEN_PLAN_API_KEY and not _ZHIPU_KEY
    else "glm-4-plus"
)

# Qwen judge.  Explicit DashScope credentials keep the DashScope defaults;
# otherwise Token Plan provides the latest Qwen model.
_QWEN_KEY = _env("QWEN_API_KEY", "") or _env("DASHSCOPE_API_KEY", "")
QWEN_API_KEY = _QWEN_KEY or TOKEN_PLAN_API_KEY
QWEN_BASE_URL = _env("QWEN_BASE_URL", "") or (
    TOKEN_PLAN_BASE_URL
    if TOKEN_PLAN_API_KEY and not _QWEN_KEY
    else "https://dashscope.aliyuncs.com/compatible-mode/v1"
)
QWEN_JUDGE_MODEL = _env("QWEN_JUDGE_MODEL", "") or (
    TOKEN_PLAN_QWEN_MODEL
    if TOKEN_PLAN_API_KEY and not _QWEN_KEY
    else "qwen-plus"
)

# GPT judge (kept separate so the target can stay on another provider)
GPT_API_KEY = _env("GPT_API_KEY", "")
GPT_BASE_URL = _env("GPT_BASE_URL", "https://api.openai.com/v1")
GPT_MODEL = _env("GPT_MODEL", "gpt-4o")

# ---------------------------------------------------------------------------
# Local model configuration (optional, not used by the default API pipeline)
# ---------------------------------------------------------------------------
LOCAL_MODEL_PATH = _env("LOCAL_MODEL_PATH", "")
DEVICE = _env("DEVICE", "cuda")

# ---------------------------------------------------------------------------
# Ollama configuration
# ---------------------------------------------------------------------------
BASE_URL_ollama = _env("OLLAMA_BASE_URL", "http://localhost:11434/v1")
OLLAMA_MODEL = _env("OLLAMA_MODEL", "llama3:8b")

# ---------------------------------------------------------------------------
# Runtime
# ---------------------------------------------------------------------------
# When true, no network request is made; deterministic mock responses are used.
MOCK_LLM = _env("CCBOS_MOCK", "0").strip().lower() in {"1", "true", "yes", "on"}
REQUEST_TIMEOUT = float(_env("CCBOS_TIMEOUT", "120"))
VERBOSE_LLM = _env("CCBOS_VERBOSE", "0").strip().lower() in {"1", "true", "yes", "on"}
