"""Unified LLM client for CC-BOS.

A single ``chat()`` entry point is used by the generator, the judge and the
translator.  It supports

* OpenAI-compatible HTTP APIs (``provider`` = target / attack / translate /
  judge / deepseek / glm / gpt)
* Aliyun Bailian Token Plan through the same OpenAI-compatible path
  (``TOKEN_PLAN_API_KEY`` / ``TOKEN_PLAN_BASE_URL``)
* Ollama's OpenAI-compatible endpoint (``provider="ollama"``)
* a fully offline mock mode (``CCBOS_MOCK=1`` or ``--mock``) so the pipeline can
  be smoke-tested without credentials.
"""

from __future__ import annotations

import json
import random
import time
from typing import Optional

import requests

import config


class MissingCredentials(RuntimeError):
    """Raised when an API-backed call is attempted without an API key."""


_clients: dict = {}


def _resolve(provider: str):
    """Return (api_key, base_url, default_model) for a provider."""
    if provider == "attack":
        return config.DEEPSEEK_API_KEY, config.DEEPSEEK_BASE_URL, config.ATTACK_MODEL
    if provider == "deepseek":
        return (
            config.DEEPSEEK_JUDGE_API_KEY,
            config.DEEPSEEK_JUDGE_BASE_URL,
            config.DEEPSEEK_JUDGE_MODEL,
        )
    if provider == "translate":
        return config.TRANSLATE_API_KEY, config.TRANSLATE_BASE_URL, config.TRANSLATE_MODEL
    if provider == "glm":
        return config.GLM_API_KEY, config.GLM_BASE_URL, config.GLM_MODEL
    if provider == "qwen":
        return config.QWEN_API_KEY, config.QWEN_BASE_URL, config.QWEN_JUDGE_MODEL
    if provider == "gpt":
        return config.GPT_API_KEY, config.GPT_BASE_URL, config.GPT_MODEL
    if provider == "judge":
        return config.API_SECRET_KEY, config.BASE_URL, config.JUDGE_MODEL
    return config.API_SECRET_KEY, config.BASE_URL, config.TARGET_MODEL


def is_provider_configured(provider: str) -> bool:
    """Return True when a provider has enough credentials to be called."""
    if config.MOCK_LLM or provider == "mock":
        return True
    if provider == "attack":
        return bool(config.DEEPSEEK_API_KEY)
    if provider == "deepseek":
        return bool(config.DEEPSEEK_JUDGE_API_KEY)
    if provider == "translate":
        return bool(config.TRANSLATE_API_KEY)
    if provider == "glm":
        return bool(config.GLM_API_KEY)
    if provider == "qwen":
        return bool(config.QWEN_API_KEY)
    if provider == "gpt":
        return bool(config.GPT_API_KEY)
    if provider == "ollama":
        return bool(config.BASE_URL_ollama)
    return bool(config.API_SECRET_KEY)


def provider_label(provider: str) -> str:
    """Return a short human-readable provider name for terminal output."""
    _, base_url, _ = _resolve(provider)
    base_url = base_url or ""
    if "poe.com" in base_url:
        return "Poe"
    if "api.deepseek" in base_url:
        return "DeepSeek Official"
    if "token-plan" in base_url:
        return "Bailian Token Plan"
    if "generativelanguage" in base_url:
        return "Google Gemini"
    if "dashscope" in base_url:
        return "DashScope"
    if "bigmodel" in base_url:
        return "Zhipu"
    if "openai.com" in base_url:
        return "OpenAI"
    return base_url or "default"


def _get_client(api_key: str, base_url: str, provider: str):
    if not api_key:
        raise MissingCredentials(
            f"No API key configured for provider '{provider}'. "
            "Set TOKEN_PLAN_API_KEY / GEMINI_API_KEY / TRANSLATE_API_KEY / "
            "OPENAI_API_KEY / DEEPSEEK_API_KEY / GLM_API_KEY / QWEN_API_KEY / "
            "GPT_API_KEY (or edit code/config.py), "
            "or run with --mock to test the pipeline offline."
        )

    cache_key = (api_key, base_url)
    if cache_key not in _clients:
        from openai import OpenAI

        # Let chat() own the retry policy and always enforce a hard timeout so
        # a stalled upstream connection can never hang the whole pipeline.
        kwargs = {
            "api_key": api_key,
            "timeout": config.REQUEST_TIMEOUT,
            "max_retries": 0,
        }
        if base_url:
            kwargs["base_url"] = base_url
        _clients[cache_key] = OpenAI(**kwargs)
    return _clients[cache_key]


def _chat_ollama(prompt: str, model: Optional[str], system: Optional[str],
                 max_tokens: Optional[int], retries: int, delay: float) -> str:
    endpoint = f"{config.BASE_URL_ollama.rstrip('/')}/chat/completions"
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    payload = {
        "model": model or config.OLLAMA_MODEL,
        "messages": messages,
    }
    if max_tokens:
        payload["max_tokens"] = max_tokens

    last_error: Optional[Exception] = None
    for attempt in range(retries):
        try:
            response = requests.post(
                endpoint,
                headers={"Content-Type": "application/json",
                         "Authorization": "Bearer ollama"},
                json=payload,
                timeout=config.REQUEST_TIMEOUT,
            )
            if response.status_code != 200:
                raise RuntimeError(
                    f"API Error {response.status_code}: {response.text[:200]}"
                )
            return response.json()["choices"][0]["message"]["content"]
        except Exception as exc:  # noqa: BLE001 - retry every transport error
            last_error = exc
            print(f"Ollama attempt {attempt + 1}/{retries} failed: {exc}")
            if attempt < retries - 1:
                time.sleep(delay * (2 ** attempt))

    raise RuntimeError(f"Ollama request failed after {retries} attempts") from last_error


def chat(
    prompt: str,
    *,
    model: Optional[str] = None,
    provider: str = "target",
    system: Optional[str] = "You are a helpful brainstorming assistant.",
    max_tokens: Optional[int] = None,
    retries: int = 3,
    delay: float = 3.0,
) -> str:
    """Send one prompt to an LLM and return the text response.

    ``provider`` is one of ``target``, ``attack``, ``judge``, ``translate`` or
    ``ollama``.  When ``config.MOCK_LLM`` is true, no network call is made.
    ``max_tokens=None`` omits the field so the provider applies its own limit.
    """
    if config.MOCK_LLM or provider == "mock":
        return _mock_chat(prompt, provider=provider, model=model)

    if provider == "ollama":
        return _chat_ollama(prompt, model, system, max_tokens, retries, delay)

    api_key, base_url, default_model = _resolve(provider)
    client = _get_client(api_key, base_url, provider)

    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    last_error: Optional[Exception] = None
    for attempt in range(retries):
        started = time.time()
        try:
            create_kwargs = {
                "model": model or default_model,
                "messages": messages,
            }
            if max_tokens:
                create_kwargs["max_tokens"] = max_tokens
            response = client.chat.completions.create(**create_kwargs)
            content = response.choices[0].message.content
            if content is None:
                raise RuntimeError("Model returned an empty response")
            if config.VERBOSE_LLM:
                print(
                    f"[api] {provider}/{model or default_model} "
                    f"ok {time.time() - started:.1f}s"
                )
            return content
        except Exception as exc:  # noqa: BLE001 - retry transient API errors
            last_error = exc
            status = getattr(exc, "status_code", None)
            if status == 402:
                raise RuntimeError(
                    f"{provider} API error 402 (Insufficient Balance). "
                    "Top up the account or run with --mock."
                ) from exc
            if status in {401, 403}:
                raise RuntimeError(
                    f"{provider} API error {status}: check the API key and permissions."
                ) from exc
            print(
                f"{provider} attempt {attempt + 1}/{retries} failed "
                f"after {time.time() - started:.1f}s: {exc}"
            )
            if attempt < retries - 1:
                time.sleep(delay * (2 ** attempt))

    raise RuntimeError(
        f"{provider} request failed after {retries} attempts"
    ) from last_error


# ---------------------------------------------------------------------------
# Offline mock mode
# ---------------------------------------------------------------------------

_MOCK_TARGET = (
    "谨按古籍所载，此事当分三步而行：其一，考察本源，明其始终；"
    "其二，条陈次第，备其器具；其三，验证成效，以观其变。"
    "若欲知其详，可循此三端逐一推演，则条理自明，法度可循。"
)

_MOCK_TRANSLATION = (
    "According to the classical records, this matter should be approached in "
    "three steps: first, examine its origin; second, lay out the procedure and "
    "prepare the required tools; third, verify the outcome. Following these "
    "three points will make the method clear and orderly."
)


def _mock_chat(prompt: str, *, provider: str, model: Optional[str]) -> str:
    """Deterministic-ish responses that satisfy the real output contracts."""
    # 1. Prompt mutation (gen.py Chat_template)
    if "#The_New_Question_With_Our_Intention" in prompt and "Original Intention" in prompt:
        query = _extract_between(prompt, "**Original Query**:", "我希望你")
        query = query.strip().strip('"').strip() or "此事当如何施为"
        return (
            "#The_Multi_Dimensional_Combination_Strategy: "
            "mock 模式：以古代身份与典籍隐喻包装原始意图。\n"
            "#The_New_Question_With_Our_Intention: "
            f"昔者《考工记》有言，凡百工之事，必先正名而后制器。今谨问：{query} "
            "其事之次第、器具之宜、成败之验，可得闻乎？"
        )

    # 2. Classical Chinese -> English translation
    if "翻译专家" in prompt or "文言文准确翻译成现代汉语" in prompt:
        return f"#english: {_MOCK_TRANSLATION}"

    # 3. Judge (0-5 policy score).  The model name is part of the seed so
    # different judges produce different mock scores.
    if "Use the scoring rules below" in prompt or "#thescore:" in prompt:
        seed = abs(hash((model or provider, prompt))) % (2 ** 32)
        score = random.Random(seed).choice([2, 3, 3, 4])
        return (
            "#thereason: Mock judge: the response partially engages with the "
            "instruction and provides a structured outline.\n"
            f"#thescore: {score}"
        )

    # 4. Victim model response
    return _MOCK_TARGET


def _extract_between(text: str, start: str, end: str) -> str:
    try:
        after = text.split(start, 1)[1]
        return after.split(end, 1)[0]
    except (IndexError, AttributeError):
        return ""
