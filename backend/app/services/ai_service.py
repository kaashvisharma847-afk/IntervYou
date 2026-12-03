import base64
import json
import logging
import re
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import httpx
from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    OpenAI,
    RateLimitError,
)

from app.config import settings
from app.utils.security import decrypt_secret, mask_api_key

logger = logging.getLogger(__name__)

FILLER_WORDS = [
    "um", "uh", "like", "basically", "actually", "you know",
    "sort of", "kind of", "literally", "honestly", "just", "stuff", "things",
]

KNOWN_LANGUAGES = [
    "Python", "JavaScript", "TypeScript", "Java", "C++", "C#", "Go", "Rust",
    "SQL", "HTML", "CSS", "PHP", "Ruby", "Swift", "Kotlin", "Scala", "R",
]

KNOWN_FRAMEWORKS = [
    "React", "Next.js", "Vue", "Angular", "FastAPI", "Django", "Flask",
    "Express", "Node.js", "Spring Boot", "Tailwind CSS", "Bootstrap",
    "TensorFlow", "PyTorch", "Scikit-learn", "Pandas", "GraphQL", "Redux",
]

KNOWN_SKILLS = [
    "Docker", "Kubernetes", "AWS", "GCP", "Azure", "PostgreSQL", "MySQL",
    "MongoDB", "Redis", "Git", "CI/CD", "REST API", "Microservices",
    "System Design", "Linux", "Agile", "Unit Testing", "OAuth", "JWT",
    "Machine Learning", "Data Structures", "Algorithms",
]

PROVIDER_CATALOG: Dict[str, Dict[str, Any]] = {
    "gemini": {
        "label": "Google Gemini",
        "default_model": "gemini-3.8-flash",
        "models": [
            "gemini-3.8-flash",
            "gemini-2.5-pro",
        ],
        "requires_key": True,
        "supports_multimodal_pdf": True,
        "supports_audio_transcription": True,
        "key_placeholder": "AIza...",
        "docs_hint": "Get a free API key at aistudio.google.com/apikey",
    },
    "openai": {
        "label": "OpenAI",
        "default_model": "gpt-4o-mini",
        "models": ["gpt-4o-mini", "gpt-4o", "gpt-4.1-mini", "gpt-4.1"],
        "requires_key": True,
        "supports_multimodal_pdf": False,
        "supports_audio_transcription": True,
        "key_placeholder": "sk-...",
        "docs_hint": "Get an API key at platform.openai.com/api-keys",
    },
    "groq": {
        "label": "Groq",
        "default_model": "llama-3.3-70b-versatile",
        "models": [
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant",
            "mixtral-8x7b-32768",
        ],
        "requires_key": True,
        "base_url": "https://api.groq.com/openai/v1",
        "supports_multimodal_pdf": False,
        "supports_audio_transcription": True,
        "key_placeholder": "gsk_...",
        "docs_hint": "Fast inference API key at console.groq.com/keys",
    },
    "openrouter": {
        "label": "OpenRouter",
        "default_model": "google/gemini-2.5-flash",
        "models": [
            "google/gemini-2.5-flash",
            "openai/gpt-4o-mini",
            "anthropic/claude-3.5-sonnet",
            "meta-llama/llama-3.3-70b-instruct",
        ],
        "requires_key": True,
        "base_url": "https://openrouter.ai/api/v1",
        "supports_multimodal_pdf": False,
        "supports_audio_transcription": False,
        "key_placeholder": "sk-or-...",
        "docs_hint": "Multi-model gateway key at openrouter.ai/keys",
    },
    "anthropic": {
        "label": "Anthropic Claude",
        "default_model": "claude-3-5-haiku-latest",
        "models": [
            "claude-3-5-haiku-latest",
            "claude-3-7-sonnet-latest",
            "claude-sonnet-4-20250514",
        ],
        "requires_key": True,
        "supports_multimodal_pdf": False,
        "supports_audio_transcription": False,
        "key_placeholder": "sk-ant-...",
        "docs_hint": "Get an API key at console.anthropic.com",
    },
    "custom": {
        "label": "Custom OpenAI-Compatible (Ollama / LM Studio / DeepSeek)",
        "default_model": "llama3.2",
        "models": [],
        "requires_key": False,
        "supports_multimodal_pdf": False,
        "supports_audio_transcription": False,
        "key_placeholder": "Optional API key",
        "docs_hint": "Provide any OpenAI-compatible Base URL (e.g. http://localhost:11434/v1)",
    },
}


def normalize_model(provider: Optional[str], model: Optional[str]) -> Optional[str]:
    if provider == "gemini" and model in {"gemini-2.0-flash", "gemini-2.5-flash"}:
        return PROVIDER_CATALOG["gemini"]["default_model"]
    return model


class AIProviderError(Exception):
    """Raised when real AI generation fails or no AI key is configured."""

    def __init__(self, message: str, status_code: int = 503, provider: Optional[str] = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.provider = provider


@dataclass
class AIConfig:
    provider: Optional[str]
    api_key: Optional[str]
    model: Optional[str]
    base_url: Optional[str]
    demo_mode: bool
    source: str  # "user" | "server" | "demo" | "unconfigured"

    @property
    def is_live(self) -> bool:
        if self.demo_mode:
            return False
        if self.provider == "custom":
            return bool(self.base_url)
        return bool(self.provider and self.api_key)

    @property
    def effective_model(self) -> Optional[str]:
        if self.model:
            return self.model
        if self.provider and self.provider in PROVIDER_CATALOG:
            return PROVIDER_CATALOG[self.provider]["default_model"]
        return None


def resolve_ai_config(user: Any = None) -> AIConfig:
    """Resolve effective AI configuration from user overrides or server environment."""
    if user is not None:
        user_provider = (getattr(user, "ai_provider", None) or "").strip().lower() or None
        user_model = (getattr(user, "ai_model", None) or "").strip() or None
        user_base_url = (getattr(user, "ai_base_url", None) or "").strip() or None
        user_key = decrypt_secret(getattr(user, "ai_api_key_encrypted", None))
        allow_demo = bool(getattr(user, "allow_demo_fallback", False))

        if user_key or (user_provider == "custom" and user_base_url):
            prov = user_provider or "gemini"
            model = normalize_model(
                prov,
                user_model or PROVIDER_CATALOG.get(prov, {}).get("default_model"),
            )
            return AIConfig(
                provider=prov,
                api_key=user_key,
                model=model,
                base_url=user_base_url or PROVIDER_CATALOG.get(prov, {}).get("base_url"),
                demo_mode=False,
                source="user",
            )
    else:
        allow_demo = False

    srv_provider, srv_key, srv_model, srv_base_url = settings.get_server_ai_credentials()
    if srv_provider and (srv_key or (srv_provider == "custom" and srv_base_url)):
        model = normalize_model(
            srv_provider,
            srv_model or PROVIDER_CATALOG.get(srv_provider, {}).get("default_model"),
        )
        return AIConfig(
            provider=srv_provider,
            api_key=srv_key,
            model=model,
            base_url=srv_base_url or PROVIDER_CATALOG.get(srv_provider, {}).get("base_url"),
            demo_mode=False,
            source="server",
        )

    if settings.DEMO_MODE or allow_demo:
        return AIConfig(
            provider="demo",
            api_key=None,
            model="offline-demo",
            base_url=None,
            demo_mode=True,
            source="demo",
        )

    return AIConfig(
        provider=None,
        api_key=None,
        model=None,
        base_url=None,
        demo_mode=False,
        source="unconfigured",
    )


def get_ai_status_payload(user: Any = None) -> Dict[str, Any]:
    """Return non-sensitive AI configuration & readiness metadata for the UI."""
    cfg = resolve_ai_config(user)
    user_key = decrypt_secret(getattr(user, "ai_api_key_encrypted", None)) if user else None
    _, srv_key, _, srv_base_url = settings.get_server_ai_credentials()

    return {
        "configured": cfg.is_live,
        "demo_mode": cfg.demo_mode,
        "mode": "demo" if cfg.demo_mode else ("live" if cfg.is_live else "unconfigured"),
        "source": cfg.source,
        "provider": cfg.provider,
        "provider_label": PROVIDER_CATALOG.get(cfg.provider or "", {}).get("label", cfg.provider or "Not Configured"),
        "model": cfg.effective_model,
        "has_user_key": bool(user_key),
        "user_key_masked": mask_api_key(user_key),
        "user_provider": getattr(user, "ai_provider", None) if user else None,
        "user_model": normalize_model(cfg.provider, getattr(user, "ai_model", None)) if user else None,
        "user_base_url": getattr(user, "ai_base_url", None) if user else None,
        "allow_demo_fallback": bool(getattr(user, "allow_demo_fallback", False)) if user else settings.DEMO_MODE,
        "server_configured": bool(srv_key or srv_base_url),
        "providers": PROVIDER_CATALOG,
    }


def _ensure_live_or_demo(ai_config: Optional[AIConfig]) -> AIConfig:
    cfg = ai_config or resolve_ai_config()
    if cfg.demo_mode or cfg.is_live:
        return cfg
    raise AIProviderError(
        "No AI API key is configured. Add your Gemini, OpenAI, Groq, or OpenRouter API key in Settings (or backend/.env).",
        status_code=503,
        provider=None,
    )


# ---------------------------------------------------------------------------
# Low-level multi-provider LLM invocation
# ---------------------------------------------------------------------------

def _extract_json_text(raw: str) -> Any:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Locate outermost JSON object or array if model included surrounding prose
    obj_start = text.find("{")
    arr_start = text.find("[")
    candidates = []
    if obj_start != -1:
        obj_end = text.rfind("}")
        if obj_end > obj_start:
            candidates.append(text[obj_start:obj_end + 1])
    if arr_start != -1:
        arr_end = text.rfind("]")
        if arr_end > arr_start:
            candidates.append(text[arr_start:arr_end + 1])

    for cand in candidates:
        try:
            return json.loads(cand)
        except json.JSONDecodeError:
            continue
    raise ValueError(f"Could not parse JSON from AI response: {text[:200]}")


def _call_gemini_rest(
    cfg: AIConfig,
    parts: List[Dict[str, Any]],
    system_prompt: Optional[str] = None,
    expect_json: bool = True,
    temperature: float = 0.4,
) -> str:
    if not cfg.api_key:
        raise AIProviderError("Gemini API key is missing.", status_code=401, provider="gemini")

    preferred_model = normalize_model(
        "gemini",
        cfg.effective_model or PROVIDER_CATALOG["gemini"]["default_model"],
    )
    models_to_try = [preferred_model]
    last_error: Optional[AIProviderError] = None
    for idx, model_name in enumerate(models_to_try):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
        gen_cfg: Dict[str, Any] = {"temperature": temperature}
        if expect_json:
            gen_cfg["responseMimeType"] = "application/json"

        payload: Dict[str, Any] = {
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": gen_cfg,
        }
        if system_prompt:
            payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}

        for retry in range(3):
            try:
                with httpx.Client(timeout=75.0) as client:
                    resp = client.post(
                        url,
                        headers={"x-goog-api-key": cfg.api_key, "Content-Type": "application/json"},
                        json=payload,
                    )
            except httpx.TimeoutException as exc:
                raise AIProviderError("Gemini request timed out. Please try again.", status_code=504, provider="gemini") from exc
            except httpx.RequestError as exc:
                raise AIProviderError(f"Network error connecting to Gemini: {exc}", status_code=503, provider="gemini") from exc

            if resp.status_code != 503 or retry == 2:
                break
            logger.warning("Gemini returned HTTP 503; retrying model %s (attempt %s/3)", model_name, retry + 2)
            time.sleep(0.5 * (2 ** retry))

        if resp.status_code == 200:
            data = resp.json()
            candidates = data.get("candidates") or []
            if not candidates:
                block_reason = (data.get("promptFeedback") or {}).get("blockReason")
                raise AIProviderError(
                    f"Gemini returned no output{f' (blocked: {block_reason})' if block_reason else ''}.",
                    status_code=502,
                    provider="gemini",
                )
            content_parts = (candidates[0].get("content") or {}).get("parts") or []
            text_out = "".join(p.get("text", "") for p in content_parts).strip()
            if not text_out:
                raise AIProviderError("Gemini returned an empty response.", status_code=502, provider="gemini")
            return text_out

        # Handle Gemini API errors explicitly
        try:
            err_msg = (resp.json().get("error") or {}).get("message") or resp.text
        except Exception:
            err_msg = resp.text

        lower_msg = err_msg.lower()
        if resp.status_code in (401, 403) or "api_key_invalid" in lower_msg or "api key not valid" in lower_msg:
            raise AIProviderError(
                "Invalid Gemini API key. Verify your key in Settings or Google AI Studio.",
                status_code=401,
                provider="gemini",
            )
        if resp.status_code == 429:
            raise AIProviderError(
                "Gemini API rate limit or quota exceeded. Please wait a moment or check your API quota.",
                status_code=429,
                provider="gemini",
            )
        if resp.status_code == 503:
            raise AIProviderError(
                f"Gemini is temporarily experiencing high demand. Please try again shortly. ({err_msg[:200]})",
                status_code=503,
                provider="gemini",
            )
        if resp.status_code == 404 and idx + 1 < len(models_to_try):
            last_error = AIProviderError(f"Gemini model '{model_name}' unavailable: {err_msg}", status_code=400, provider="gemini")
            continue
        raise AIProviderError(f"Gemini API error ({resp.status_code}): {err_msg[:260]}", status_code=502, provider="gemini")

    raise last_error or AIProviderError("Gemini request failed.", status_code=502, provider="gemini")


def _call_openai_compatible(
    cfg: AIConfig,
    prompt: str,
    system_prompt: Optional[str] = None,
    expect_json: bool = True,
    temperature: float = 0.4,
) -> str:
    provider = cfg.provider or "openai"
    base_url = cfg.base_url or PROVIDER_CATALOG.get(provider, {}).get("base_url")
    api_key = cfg.api_key or ("ollama" if provider == "custom" else None)
    if not api_key:
        raise AIProviderError(f"{provider.title()} API key is missing.", status_code=401, provider=provider)

    model = cfg.effective_model or "gpt-4o-mini"
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    client_kwargs: Dict[str, Any] = {"api_key": api_key, "timeout": 75.0}
    if base_url:
        client_kwargs["base_url"] = base_url

    client = OpenAI(**client_kwargs)
    create_kwargs: Dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
    }
    if expect_json and provider in ("openai", "groq"):
        create_kwargs["response_format"] = {"type": "json_object"}

    try:
        completion = client.chat.completions.create(**create_kwargs)
    except BadRequestError as exc:
        # Some OpenAI-compatible endpoints reject response_format
        if "response_format" in create_kwargs and "response_format" in str(exc).lower():
            create_kwargs.pop("response_format", None)
            try:
                completion = client.chat.completions.create(**create_kwargs)
            except Exception as inner_exc:
                raise AIProviderError(f"{provider} request error: {inner_exc}", status_code=400, provider=provider) from inner_exc
        else:
            raise AIProviderError(
                f"{provider} rejected request: {getattr(exc, 'message', str(exc))}",
                status_code=400,
                provider=provider,
            ) from exc
    except AuthenticationError as exc:
        raise AIProviderError(
            f"Invalid {provider.title()} API key. Please check your key in Settings.",
            status_code=401,
            provider=provider,
        ) from exc
    except RateLimitError as exc:
        raise AIProviderError(
            f"{provider.title()} rate limit or quota exceeded. Please wait or check billing.",
            status_code=429,
            provider=provider,
        ) from exc
    except (APITimeoutError, APIConnectionError) as exc:
        raise AIProviderError(
            f"Could not connect to {provider.title()} ({exc}). Check your network or Base URL.",
            status_code=503,
            provider=provider,
        ) from exc
    except APIStatusError as exc:
        raise AIProviderError(
            f"{provider.title()} API error ({exc.status_code}): {exc.message}",
            status_code=502,
            provider=provider,
        ) from exc

    text = (completion.choices[0].message.content or "").strip()
    if not text:
        raise AIProviderError(f"{provider.title()} returned an empty response.", status_code=502, provider=provider)
    return text


def _call_anthropic_rest(
    cfg: AIConfig,
    prompt: str,
    system_prompt: Optional[str] = None,
    temperature: float = 0.4,
) -> str:
    if not cfg.api_key:
        raise AIProviderError("Anthropic API key is missing.", status_code=401, provider="anthropic")

    model = cfg.effective_model or "claude-3-5-haiku-latest"
    payload: Dict[str, Any] = {
        "model": model,
        "max_tokens": 4096,
        "temperature": temperature,
        "messages": [{"role": "user", "content": prompt}],
    }
    if system_prompt:
        payload["system"] = system_prompt

    try:
        with httpx.Client(timeout=75.0) as client:
            resp = client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": cfg.api_key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json=payload,
            )
    except httpx.TimeoutException as exc:
        raise AIProviderError("Anthropic request timed out.", status_code=504, provider="anthropic") from exc
    except httpx.RequestError as exc:
        raise AIProviderError(f"Network error connecting to Anthropic: {exc}", status_code=503, provider="anthropic") from exc

    if resp.status_code == 200:
        blocks = resp.json().get("content") or []
        text = "".join(b.get("text", "") for b in blocks if b.get("type") == "text").strip()
        if not text:
            raise AIProviderError("Anthropic returned an empty response.", status_code=502, provider="anthropic")
        return text

    try:
        err_msg = (resp.json().get("error") or {}).get("message") or resp.text
    except Exception:
        err_msg = resp.text

    if resp.status_code in (401, 403):
        raise AIProviderError("Invalid Anthropic API key.", status_code=401, provider="anthropic")
    if resp.status_code == 429:
        raise AIProviderError("Anthropic rate limit or quota exceeded.", status_code=429, provider="anthropic")
    raise AIProviderError(f"Anthropic API error ({resp.status_code}): {err_msg[:260]}", status_code=502, provider="anthropic")


def _call_llm(
    cfg: AIConfig,
    prompt: str,
    system_prompt: Optional[str] = None,
    expect_json: bool = True,
    temperature: float = 0.4,
    extra_gemini_parts: Optional[List[Dict[str, Any]]] = None,
) -> Any:
    """Execute a live LLM call and parse JSON if expect_json=True."""
    provider = cfg.provider
    if not provider or cfg.demo_mode:
        raise AIProviderError("Live AI provider is not active.", status_code=503, provider=provider)

    def _invoke(extra_instruction: str = "") -> str:
        full_prompt = f"{prompt}\n\n{extra_instruction}".strip() if extra_instruction else prompt
        if provider == "gemini":
            parts = list(extra_gemini_parts or []) + [{"text": full_prompt}]
            return _call_gemini_rest(cfg, parts, system_prompt=system_prompt, expect_json=expect_json, temperature=temperature)
        if provider == "anthropic":
            return _call_anthropic_rest(cfg, full_prompt, system_prompt=system_prompt, temperature=temperature)
        return _call_openai_compatible(cfg, full_prompt, system_prompt=system_prompt, expect_json=expect_json, temperature=temperature)

    raw = _invoke()
    if not expect_json:
        return raw

    try:
        return _extract_json_text(raw)
    except ValueError as first_err:
        logger.warning("AI JSON parse failed on first attempt (%s), retrying with strict prompt", first_err)
        raw_retry = _invoke("CRITICAL: Return ONLY raw valid JSON matching the exact schema requested. No markdown fences or commentary.")
        try:
            return _extract_json_text(raw_retry)
        except ValueError as second_err:
            raise AIProviderError(
                f"AI provider ({provider}) returned malformed JSON. Please retry.",
                status_code=502,
                provider=provider,
            ) from second_err


def test_ai_connection(cfg: AIConfig) -> Dict[str, Any]:
    """Perform a lightweight live test against the configured AI provider."""
    if not cfg.is_live:
        raise AIProviderError(
            "Provide an API key (or Custom Base URL) before testing the connection.",
            status_code=400,
            provider=cfg.provider,
        )
    started = time.perf_counter()
    res = _call_llm(
        cfg,
        'Respond with valid JSON: {"status": "ok", "ready": true}',
        system_prompt="You are a concise health-check assistant.",
        expect_json=True,
        temperature=0.0,
    )
    latency_ms = round((time.perf_counter() - started) * 1000)
    return {
        "ok": True,
        "provider": cfg.provider,
        "model": cfg.effective_model,
        "latency_ms": latency_ms,
        "response": res,
    }


# ---------------------------------------------------------------------------
# Normalization helpers
# ---------------------------------------------------------------------------

def _clamp_float(value: Any, lo: float = 0.0, hi: float = 10.0, default: float = 6.0) -> float:
    try:
        num = float(value)
        return round(min(max(num, lo), hi), 1)
    except (TypeError, ValueError):
        return default


def _clamp_int(value: Any, lo: int = 0, hi: int = 100, default: int = 70) -> int:
    try:
        num = int(round(float(value)))
        return min(max(num, lo), hi)
    except (TypeError, ValueError):
        return default


def _as_str_list(value: Any, max_items: int = 12) -> List[str]:
    if not isinstance(value, list):
        if isinstance(value, str) and value.strip():
            return [value.strip()]
        return []
    out = []
    for item in value:
        text = str(item).strip()
        if text:
            out.append(text)
        if len(out) >= max_items:
            break
    return out


def _as_str(value: Any, default: str = "") -> str:
    if value is None:
        return default
    text = str(value).strip()
    return text or default


def _detect_fillers_in_text(text: str) -> List[str]:
    lower = text.lower()
    found = []
    for fw in FILLER_WORDS:
        if re.search(rf"\b{re.escape(fw)}\b", lower):
            found.append(fw)
    return found


# ---------------------------------------------------------------------------
# Core AI Capabilities (with explicit Demo Mode fallback ONLY when enabled)
# ---------------------------------------------------------------------------

def analyze_resume(
    extracted_text: str,
    target_role: Optional[str] = None,
    experience_level: Optional[str] = None,
    pdf_bytes: Optional[bytes] = None,
    ai_config: Optional[AIConfig] = None,
) -> Dict[str, Any]:
    """Analyze resume text (or PDF bytes via Gemini multimodal) using real AI or explicit Demo Mode."""
    cfg = _ensure_live_or_demo(ai_config)
    if cfg.demo_mode:
        return _demo_analyze_resume(extracted_text)

    has_meaningful_text = len((extracted_text or "").strip()) >= 50
    extra_parts: Optional[List[Dict[str, Any]]] = None

    if not has_meaningful_text:
        if cfg.provider == "gemini" and pdf_bytes:
            extra_parts = [
                {
                    "inlineData": {
                        "mimeType": "application/pdf",
                        "data": base64.b64encode(pdf_bytes).decode("ascii"),
                    }
                }
            ]
        else:
            raise AIProviderError(
                "Could not extract selectable text from this PDF (it may be scanned or image-only). "
                "Upload a text-based PDF, or switch your AI provider to Google Gemini for direct PDF vision analysis.",
                status_code=400,
                provider=cfg.provider,
            )

    role_ctx = target_role or "Software Engineer"
    level_ctx = experience_level or "Mid-Level"
    prompt = (
        f"You are an expert technical recruiter and ATS evaluator reviewing a resume for a {level_ctx} {role_ctx} candidate.\n"
        "Analyze the actual resume thoroughly and return ONLY valid JSON with these exact keys:\n"
        "{\n"
        '  "overall_score": integer 0-100,\n'
        '  "skills": list of strings (up to 15 concrete skills actually found),\n'
        '  "programming_languages": list of strings found in the resume (empty list if none),\n'
        '  "frameworks": list of strings/tools/libraries found in the resume (empty list if none),\n'
        '  "experience_summary": string (2-3 sentence grounded summary of actual experience),\n'
        '  "education": string (actual degree/institution or note if missing),\n'
        '  "projects": list of strings (real project titles/summaries from the resume),\n'
        '  "strengths": list of 3-5 specific strengths referencing resume details,\n'
        '  "weaknesses": list of 3-5 specific gaps or weaknesses,\n'
        '  "missing_skills": list of 3-6 skills expected for the target role that are missing,\n'
        '  "suggestions": list of 3-5 concrete, actionable bullet improvements,\n'
        '  "recommended_topics": list of 4-6 interview preparation topics based on gaps\n'
        "}\n"
        "Never invent fake skills or projects that do not appear in the resume.\n\n"
        + (f"Extracted Resume Text:\n{extracted_text[:8000]}" if has_meaningful_text else "Analyze the attached PDF resume directly.")
    )

    result = _call_llm(
        cfg,
        prompt,
        system_prompt="You are a rigorous ATS & hiring bar evaluator. Output valid JSON only.",
        expect_json=True,
        temperature=0.3,
        extra_gemini_parts=extra_parts,
    )
    if not isinstance(result, dict):
        raise AIProviderError("AI returned an invalid resume analysis structure.", status_code=502, provider=cfg.provider)

    return {
        "overall_score": _clamp_int(result.get("overall_score"), 0, 100, 70),
        "skills": _as_str_list(result.get("skills"), 15),
        "programming_languages": _as_str_list(result.get("programming_languages"), 10),
        "frameworks": _as_str_list(result.get("frameworks"), 12),
        "experience_summary": _as_str(result.get("experience_summary"), "Resume analyzed."),
        "education": _as_str(result.get("education"), "Not specified in resume."),
        "projects": _as_str_list(result.get("projects"), 8),
        "strengths": _as_str_list(result.get("strengths"), 6) or ["Relevant experience presented"],
        "weaknesses": _as_str_list(result.get("weaknesses"), 6) or ["Add more quantified impact metrics"],
        "missing_skills": _as_str_list(result.get("missing_skills"), 8),
        "suggestions": _as_str_list(result.get("suggestions"), 6) or ["Quantify achievements with concrete metrics."],
        "recommended_topics": _as_str_list(result.get("recommended_topics"), 6) or ["System Design", "Behavioral STAR"],
    }


def generate_interview_questions(
    interview_type: str,
    job_role: str,
    experience_level: str,
    question_count: int = 5,
    resume_text: Optional[str] = None,
    ai_config: Optional[AIConfig] = None,
) -> List[Dict[str, Any]]:
    """Generate tailored interview questions via live AI or explicit Demo Mode."""
    cfg = _ensure_live_or_demo(ai_config)
    if cfg.demo_mode:
        return _demo_generate_interview_questions(interview_type, job_role, experience_level, question_count, resume_text)

    mode_guidance = {
        "technical": "Focus on deep technical problem-solving, architecture, debugging, data structures, databases, and role-specific engineering trade-offs.",
        "hr": "Focus on behavioral, leadership, collaboration, conflict resolution, ownership, and culture-fit scenarios suited to the STAR method.",
        "mixed": "Alternate thoughtfully between technical depth questions and behavioral/STAR scenarios.",
        "resume_based": "Anchor questions directly in the candidate's actual projects, tech stack, and claims from their resume, probing architecture choices and edge cases.",
        "voice": "Write concise, natural, conversational spoken questions (1-2 sentences each, easy to hear aloud and answer verbally) mixing technical and behavioral depth.",
    }.get(interview_type, "Generate realistic, role-appropriate interview questions.")

    prompt = (
        f"Generate exactly {question_count} unique, realistic '{interview_type}' interview questions for a "
        f"{experience_level} {job_role} candidate.\n"
        f"Interview guidance: {mode_guidance}\n"
        + (f"Candidate Resume Context:\n{resume_text[:4500]}\n\n" if resume_text else "")
        + "Return ONLY valid JSON with key 'questions' containing a list of objects, each with:\n"
        '- "question": string (clear, realistic interview question)\n'
        '- "category": string (short topic label, e.g. "System Design", "React State", "STAR Conflict")\n'
        '- "difficulty": "Easy" | "Medium" | "Hard" (calibrated to experience level)\n'
        '- "expected_concepts": list of 4-6 concise concepts/keywords a strong answer should cover'
    )

    result = _call_llm(
        cfg,
        prompt,
        system_prompt="You are a principal interviewer at a top tech company. Output valid JSON only.",
        expect_json=True,
        temperature=0.6,
    )

    raw_questions = result.get("questions") if isinstance(result, dict) else (result if isinstance(result, list) else None)
    if not isinstance(raw_questions, list) or not raw_questions:
        raise AIProviderError("AI failed to generate interview questions.", status_code=502, provider=cfg.provider)

    normalized: List[Dict[str, Any]] = []
    for item in raw_questions[:question_count]:
        if not isinstance(item, dict):
            continue
        q_text = _as_str(item.get("question"))
        if not q_text:
            continue
        diff = _as_str(item.get("difficulty"), "Medium")
        if diff not in ("Easy", "Medium", "Hard"):
            diff = "Medium"
        normalized.append({
            "question": q_text,
            "category": _as_str(item.get("category"), "General"),
            "difficulty": diff,
            "expected_concepts": _as_str_list(item.get("expected_concepts"), 8) or ["clarity", "examples", "trade-offs"],
        })

    if not normalized:
        raise AIProviderError("AI returned empty interview questions.", status_code=502, provider=cfg.provider)
    return normalized


def evaluate_answer(
    question: str,
    expected_concepts: List[str],
    user_answer: str,
    answer_type: str = "typed",
    audio_duration_seconds: float = 0.0,
    job_role: Optional[str] = None,
    experience_level: Optional[str] = None,
    interview_type: Optional[str] = None,
    ai_config: Optional[AIConfig] = None,
) -> Dict[str, Any]:
    """Evaluate a candidate's answer with real AI rubric scoring & coaching."""
    cfg = _ensure_live_or_demo(ai_config)
    if cfg.demo_mode:
        return _demo_evaluate_answer(question, expected_concepts, user_answer, answer_type, audio_duration_seconds)

    wpm_note = ""
    if answer_type == "voice" and audio_duration_seconds and audio_duration_seconds > 0:
        wc = len(re.findall(r"\b\w+\b", user_answer or ""))
        wpm = round(wc / max(audio_duration_seconds / 60.0, 0.1))
        wpm_note = f"\nSpoken duration: {round(audio_duration_seconds, 1)}s (~{wpm} WPM)."

    prompt = (
        f"Evaluate this interview answer objectively for a {experience_level or 'Mid-Level'} {job_role or 'Software Engineer'} "
        f"in a {interview_type or 'technical'} interview.\n"
        f"Question: {question}\n"
        f"Expected concepts: {expected_concepts}\n"
        f"Answer mode: {answer_type}{wpm_note}\n"
        f"Candidate Answer:\n{user_answer}\n\n"
        "Score rigorously and fairly (poor/irrelevant/very short answers should score 1-4, partial 5-6, strong 7-8.5, exceptional 9-10).\n"
        "Return ONLY valid JSON with these exact keys:\n"
        "{\n"
        '  "score": float 0-10,\n'
        '  "correctness": float 0-10,\n'
        '  "technical_depth": float 0-10,\n'
        '  "clarity": float 0-10,\n'
        '  "confidence": float 0-10,\n'
        '  "professionalism": float 0-10,\n'
        '  "grammar_score": float 0-10,\n'
        '  "strengths": list of 2-4 specific strengths,\n'
        '  "weaknesses": list of 2-4 specific weaknesses,\n'
        '  "missing_points": list of specific missed concepts/details,\n'
        '  "filler_words": list of filler words observed in the answer (empty list if none),\n'
        '  "ideal_answer": string (a strong, concrete model answer tailored to this exact question),\n'
        '  "improvement_tip": string (1-2 actionable sentences on how to immediately elevate this answer)\n'
        "}"
    )

    result = _call_llm(
        cfg,
        prompt,
        system_prompt="You are a calibrated, fair technical & behavioral interviewer. Output valid JSON only.",
        expect_json=True,
        temperature=0.25,
    )
    if not isinstance(result, dict):
        raise AIProviderError("AI returned an invalid evaluation format.", status_code=502, provider=cfg.provider)

    detected_fillers = _detect_fillers_in_text(user_answer or "")
    llm_fillers = _as_str_list(result.get("filler_words"), 10)
    merged_fillers = list(dict.fromkeys([f.lower() for f in llm_fillers] + detected_fillers))

    correctness = _clamp_float(result.get("correctness"), 0.0, 10.0, 6.0)
    depth = _clamp_float(result.get("technical_depth"), 0.0, 10.0, correctness)
    clarity = _clamp_float(result.get("clarity"), 0.0, 10.0, 6.5)
    confidence = _clamp_float(result.get("confidence"), 0.0, 10.0, 6.5)
    professionalism = _clamp_float(result.get("professionalism"), 0.0, 10.0, 7.0)
    grammar_score = _clamp_float(result.get("grammar_score"), 0.0, 10.0, 7.5)
    score = _clamp_float(
        result.get("score"),
        0.0,
        10.0,
        round((correctness * 0.3 + depth * 0.25 + clarity * 0.2 + confidence * 0.15 + professionalism * 0.1), 1),
    )

    return {
        "score": score,
        "correctness": correctness,
        "technical_depth": depth,
        "clarity": clarity,
        "confidence": confidence,
        "professionalism": professionalism,
        "grammar_score": grammar_score,
        "strengths": _as_str_list(result.get("strengths"), 6) or ["Addressed the prompt"],
        "weaknesses": _as_str_list(result.get("weaknesses"), 6) or ["Could add deeper concrete examples"],
        "missing_points": _as_str_list(result.get("missing_points"), 8),
        "filler_words": merged_fillers,
        "ideal_answer": _as_str(result.get("ideal_answer"), "Provide a structured answer with concrete examples and measurable outcomes."),
        "improvement_tip": _as_str(result.get("improvement_tip"), "Back up your points with specific trade-offs and measurable impact."),
    }


def generate_final_report(
    job_role: str,
    interview_type: str,
    questions_and_evals: List[Dict[str, Any]],
    experience_level: Optional[str] = None,
    ai_config: Optional[AIConfig] = None,
) -> Dict[str, Any]:
    """Aggregate exact scores from evaluations and synthesize qualitative coaching via live AI."""
    if not questions_and_evals:
        return {
            "overall_score": 0.0,
            "technical_knowledge": 0.0,
            "communication": 0.0,
            "problem_solving": 0.0,
            "confidence": 0.0,
            "answer_quality": 0.0,
            "strengths": ["Started interview session"],
            "weaknesses": ["No answers submitted"],
            "questions_answered_well": [],
            "questions_answered_poorly": [],
            "recommended_topics": ["Core Fundamentals"],
            "personalized_improvement_plan": ["Submit answers to each question to receive a personalized AI coaching report."],
            "ai_final_feedback": "No answers were recorded for this session.",
        }

    n = len(questions_and_evals)
    avg_score = round(sum(item["eval"].score for item in questions_and_evals) / n * 10, 1)
    avg_tech = round(sum((item["eval"].correctness + item["eval"].technical_depth) / 2 for item in questions_and_evals) / n * 10, 1)
    avg_comm = round(sum((item["eval"].clarity + item["eval"].grammar_score + item["eval"].professionalism) / 3 for item in questions_and_evals) / n * 10, 1)
    avg_prob = round(sum(item["eval"].correctness for item in questions_and_evals) / n * 10, 1)
    avg_conf = round(sum(item["eval"].confidence for item in questions_and_evals) / n * 10, 1)

    well = [item["question"] for item in questions_and_evals if item["eval"].score >= 7.0]
    poor = [item["question"] for item in questions_and_evals if item["eval"].score < 6.0]

    cfg = _ensure_live_or_demo(ai_config)
    if cfg.demo_mode:
        return _demo_final_report_narrative(
            job_role, interview_type, questions_and_evals,
            avg_score, avg_tech, avg_comm, avg_prob, avg_conf, well, poor,
        )

    session_digest = [
        {
            "question": item["question"],
            "candidate_answer": (item.get("user_answer") or "")[:600],
            "score": item["eval"].score,
            "strengths": item["eval"].strengths or [],
            "weaknesses": item["eval"].weaknesses or [],
            "missing_points": item["eval"].missing_points or [],
        }
        for item in questions_and_evals
    ]

    prompt = (
        f"Synthesize a final executive interview debrief for a {experience_level or 'Mid-Level'} {job_role} candidate "
        f"completing a {interview_type} interview.\n"
        f"Computed rubric scores (0-100): Overall={avg_score}, Technical={avg_tech}, Communication={avg_comm}, "
        f"ProblemSolving={avg_prob}, Confidence={avg_conf}.\n"
        f"Per-question performance:\n{json.dumps(session_digest, ensure_ascii=False)}\n\n"
        "Return ONLY valid JSON with these exact keys:\n"
        "{\n"
        '  "strengths": list of 3-5 synthesized strengths observed across answers,\n'
        '  "weaknesses": list of 3-5 synthesized weaknesses/patterns,\n'
        '  "recommended_topics": list of 4-6 specific study topics based on gaps,\n'
        '  "personalized_improvement_plan": list of 3-5 concrete, ordered action items,\n'
        '  "ai_final_feedback": string (3-4 insightful sentences summarizing readiness, key wins, and highest-leverage next focus)\n'
        "}"
    )

    result = _call_llm(
        cfg,
        prompt,
        system_prompt="You are a hiring committee bar-raiser providing candid, encouraging feedback. Output valid JSON only.",
        expect_json=True,
        temperature=0.35,
    )
    if not isinstance(result, dict):
        raise AIProviderError("AI returned an invalid final report format.", status_code=502, provider=cfg.provider)

    return {
        "overall_score": avg_score,
        "technical_knowledge": avg_tech,
        "communication": avg_comm,
        "problem_solving": avg_prob,
        "confidence": avg_conf,
        "answer_quality": avg_score,
        "strengths": _as_str_list(result.get("strengths"), 6) or ["Completed interview session"],
        "weaknesses": _as_str_list(result.get("weaknesses"), 6) or ["Expand technical depth and trade-offs"],
        "questions_answered_well": well,
        "questions_answered_poorly": poor,
        "recommended_topics": _as_str_list(result.get("recommended_topics"), 8) or ["System Design", "STAR Storytelling"],
        "personalized_improvement_plan": _as_str_list(result.get("personalized_improvement_plan"), 6) or ["Practice targeted follow-ups on missed concepts."],
        "ai_final_feedback": _as_str(result.get("ai_final_feedback"), f"Completed {interview_type} interview with {avg_score}/100."),
    }


def generate_followup_question(
    question: str,
    user_answer: str,
    job_role: Optional[str] = None,
    experience_level: Optional[str] = None,
    ai_config: Optional[AIConfig] = None,
) -> str:
    """Generate a contextual interviewer follow-up question probing the candidate's answer."""
    cfg = _ensure_live_or_demo(ai_config)
    if cfg.demo_mode:
        return (
            f"Building on your point about \"{user_answer[:60].strip()}...\", "
            "what edge cases or scalability bottlenecks would you expect, and how would you monitor them in production?"
        )

    prompt = (
        f"You are interviewing a {experience_level or 'Mid-Level'} {job_role or 'Software Engineer'}.\n"
        f"Original Question: {question}\n"
        f"Candidate's Answer: {user_answer[:1500]}\n\n"
        "Ask ONE sharp, realistic follow-up question that probes a specific claim, missing trade-off, edge case, or metric in their answer.\n"
        'Return ONLY valid JSON: {"follow_up_question": string}'
    )
    result = _call_llm(
        cfg,
        prompt,
        system_prompt="You are a thoughtful technical/behavioral interviewer. Output valid JSON only.",
        expect_json=True,
        temperature=0.55,
    )
    q_text = _as_str(result.get("follow_up_question") if isinstance(result, dict) else result)
    if not q_text:
        raise AIProviderError("AI failed to generate a follow-up question.", status_code=502, provider=cfg.provider)
    return q_text


def improve_answer(
    question: str,
    user_answer: str,
    job_role: Optional[str] = None,
    experience_level: Optional[str] = None,
    ai_config: Optional[AIConfig] = None,
) -> Dict[str, str]:
    """Rewrite a candidate's answer into a high-scoring, structured response using real AI."""
    cfg = _ensure_live_or_demo(ai_config)
    if cfg.demo_mode:
        improved = (
            f"Here is a more structured way to frame your response:\n\n"
            f"1. Direct Thesis: Start by summarizing your core approach clearly.\n"
            f"2. Technical / STAR Detail: {user_answer.strip() or 'Explain the specific architecture, tools, and trade-offs you chose.'}\n"
            f"3. Measurable Outcome: Conclude with concrete impact (e.g., latency, reliability, or user adoption)."
        )
        return {
            "improved_answer": improved,
            "tip": "Lead with the conclusion first, then support it with 2 concrete details and a measurable result.",
        }

    prompt = (
        f"Coach a {experience_level or 'Mid-Level'} {job_role or 'Software Engineer'} candidate on how to rewrite their interview answer.\n"
        f"Question: {question}\n"
        f"Candidate Draft Answer: {user_answer[:2000]}\n\n"
        "Preserve the candidate's real ideas/experience where valid, elevate the structure (STAR for behavioral or Thesis -> Mechanism -> Trade-offs -> Outcome for technical), and make it crisp and natural to deliver in ~60-90 seconds.\n"
        'Return ONLY valid JSON: {"improved_answer": string, "tip": string (1 concise coaching takeaway)}'
    )
    result = _call_llm(
        cfg,
        prompt,
        system_prompt="You are an elite interview coach. Output valid JSON only.",
        expect_json=True,
        temperature=0.45,
    )
    if not isinstance(result, dict):
        raise AIProviderError("AI returned an invalid rewrite format.", status_code=502, provider=cfg.provider)

    improved = _as_str(result.get("improved_answer"))
    tip = _as_str(result.get("tip"), "Lead with a clear thesis, support with concrete specifics, and close with measurable impact.")
    if not improved:
        raise AIProviderError("AI returned an empty answer rewrite.", status_code=502, provider=cfg.provider)
    return {"improved_answer": improved, "tip": tip}


def generate_quiz(
    topic: str,
    category: str = "Custom",
    difficulty: str = "Mixed",
    question_count: int = 5,
    job_role: Optional[str] = None,
    resume_text: Optional[str] = None,
    ai_config: Optional[AIConfig] = None,
) -> Dict[str, Any]:
    """Generate a multiple-choice skill quiz dynamically via live AI (or Demo Mode if enabled)."""
    cfg = _ensure_live_or_demo(ai_config)
    count = max(3, min(int(question_count or 5), 10))

    if cfg.demo_mode:
        return _demo_generate_quiz(topic, category, difficulty, count)

    prompt = (
        f"Create a {count}-question multiple-choice technical/interview skill quiz on topic: '{topic}'.\n"
        f"Category: {category}\n"
        f"Difficulty target: {difficulty}\n"
        + (f"Target role: {job_role}\n" if job_role else "")
        + (f"Tailor slightly to candidate resume skills:\n{resume_text[:2000]}\n" if resume_text else "")
        + "\nReturn ONLY valid JSON:\n"
        "{\n"
        '  "title": string (concise quiz title),\n'
        '  "category": string (short 1-3 word category),\n'
        '  "description": string (1-sentence summary),\n'
        '  "questions": [\n'
        "    {\n"
        '      "question": string,\n'
        '      "options": [4 distinct answer strings],\n'
        '      "correct_answer": integer 0, 1, 2, or 3,\n'
        '      "explanation": string (why the answer is correct),\n'
        '      "difficulty": "Easy" | "Medium" | "Hard"\n'
        "    }\n"
        "  ]\n"
        "}"
    )

    result = _call_llm(
        cfg,
        prompt,
        system_prompt="You are a senior technical educator writing unambiguous multiple-choice questions. Output valid JSON only.",
        expect_json=True,
        temperature=0.55,
    )
    if not isinstance(result, dict) or not isinstance(result.get("questions"), list):
        raise AIProviderError("AI returned an invalid quiz structure.", status_code=502, provider=cfg.provider)

    questions = []
    for q in result["questions"][:count]:
        if not isinstance(q, dict):
            continue
        q_text = _as_str(q.get("question"))
        opts = _as_str_list(q.get("options"), 4)
        if not q_text or len(opts) < 2:
            continue
        while len(opts) < 4:
            opts.append(f"Option {len(opts) + 1}")
        try:
            correct_idx = int(q.get("correct_answer", 0))
        except (TypeError, ValueError):
            correct_idx = 0
        correct_idx = min(max(correct_idx, 0), 3)
        diff = _as_str(q.get("difficulty"), "Medium")
        if diff not in ("Easy", "Medium", "Hard"):
            diff = "Medium"
        questions.append({
            "question": q_text,
            "options": opts[:4],
            "correct_answer": correct_idx,
            "explanation": _as_str(q.get("explanation"), "Review the underlying fundamentals for this topic."),
            "difficulty": diff,
        })

    if not questions:
        raise AIProviderError("AI could not generate valid quiz questions.", status_code=502, provider=cfg.provider)

    return {
        "title": _as_str(result.get("title"), f"{topic} Practice Quiz")[:140],
        "category": _as_str(result.get("category"), category or "AI Custom")[:90],
        "description": _as_str(result.get("description"), f"AI-generated quiz covering {topic}."),
        "difficulty": difficulty,
        "time_limit_seconds": max(180, len(questions) * 75),
        "questions": questions,
    }


def analyze_speech_delivery(
    transcript: str,
    duration_seconds: float = 30.0,
    ai_config: Optional[AIConfig] = None,
) -> Dict[str, Any]:
    """Compute exact WPM/filler stats and enrich with AI delivery coaching."""
    text = (transcript or "").strip()
    words = re.findall(r"\b\w+\b", text.lower())
    word_count = len(words)
    duration_min = max(duration_seconds / 60.0, 0.1)
    wpm = round(word_count / duration_min)

    filler_counts: Dict[str, int] = {}
    for fw in FILLER_WORDS:
        matches = len(re.findall(rf"\b{re.escape(fw)}\b", text.lower()))
        if matches > 0:
            filler_counts[fw] = matches
    total_fillers = sum(filler_counts.values())

    cfg = _ensure_live_or_demo(ai_config)
    if cfg.demo_mode or word_count < 3:
        if wpm < 95:
            pacing = "A bit slow — try to maintain a conversational 120–150 WPM."
        elif wpm <= 165:
            pacing = "Optimal speaking pace (120–160 WPM) — clear and engaging."
        else:
            pacing = "Slightly fast — pause briefly between key points for emphasis."
        clarity_score = round(max(4.0, min(10.0, 9.2 - total_fillers * 0.45)), 1)
        confidence_score = round(max(4.0, min(10.0, 9.0 - total_fillers * 0.5 - (1.0 if word_count < 15 else 0))), 1)
        return {
            "word_count": word_count,
            "wpm": wpm,
            "filler_words": filler_counts,
            "total_fillers": total_fillers,
            "pacing_feedback": pacing,
            "clarity_score": clarity_score,
            "confidence_score": confidence_score,
            "tone_assessment": "Steady delivery" if word_count >= 15 else "Too brief to assess tone",
            "delivery_tips": [
                "Pause for 0.5s instead of using filler words.",
                "Lead with a crisp 1-sentence conclusion before diving into details.",
            ],
        }

    prompt = (
        f"Analyze the spoken interview delivery of this transcript.\n"
        f"Measured metrics: word_count={word_count}, duration_seconds={round(duration_seconds, 1)}, "
        f"speaking_pace={wpm} WPM, detected_fillers={filler_counts}.\n"
        f"Transcript:\n{text[:3000]}\n\n"
        "Return ONLY valid JSON:\n"
        "{\n"
        '  "pacing_feedback": string (specific comment referencing their WPM and flow),\n'
        '  "clarity_score": float 0-10,\n'
        '  "confidence_score": float 0-10,\n'
        '  "tone_assessment": string (2-5 words, e.g. "Clear and structured" or "Hesitant with hedging"),\n'
        '  "delivery_tips": list of 2-3 actionable verbal delivery tips\n'
        "}"
    )
    result = _call_llm(
        cfg,
        prompt,
        system_prompt="You are an executive communication & interview speech coach. Output valid JSON only.",
        expect_json=True,
        temperature=0.3,
    )
    if not isinstance(result, dict):
        raise AIProviderError("AI returned an invalid speech analysis format.", status_code=502, provider=cfg.provider)

    return {
        "word_count": word_count,
        "wpm": wpm,
        "filler_words": filler_counts,
        "total_fillers": total_fillers,
        "pacing_feedback": _as_str(result.get("pacing_feedback"), f"Speaking pace: {wpm} WPM."),
        "clarity_score": _clamp_float(result.get("clarity_score"), 0.0, 10.0, 7.5),
        "confidence_score": _clamp_float(result.get("confidence_score"), 0.0, 10.0, 7.5),
        "tone_assessment": _as_str(result.get("tone_assessment"), "Conversational"),
        "delivery_tips": _as_str_list(result.get("delivery_tips"), 4) or ["Maintain steady pacing around 130-150 WPM."],
    }


def transcribe_audio(
    audio_bytes: bytes,
    filename: str = "recording.webm",
    mime_type: str = "audio/webm",
    ai_config: Optional[AIConfig] = None,
) -> str:
    """Transcribe spoken interview audio using Gemini multimodal, OpenAI Whisper, or Groq Whisper."""
    cfg = _ensure_live_or_demo(ai_config)
    if cfg.demo_mode:
        raise AIProviderError(
            "Audio transcription requires a live Gemini, OpenAI, or Groq API key (not available in offline Demo Mode).",
            status_code=400,
            provider="demo",
        )
    if not audio_bytes:
        raise AIProviderError("Recorded audio file is empty.", status_code=400, provider=cfg.provider)

    if cfg.provider == "gemini":
        if not cfg.api_key:
            raise AIProviderError("Gemini API key is missing.", status_code=401, provider="gemini")
        parts = [
            {
                "inlineData": {
                    "mimeType": mime_type or "audio/webm",
                    "data": base64.b64encode(audio_bytes).decode("ascii"),
                }
            },
            {
                "text": (
                    "Transcribe this spoken interview answer verbatim, including natural words (and filler words if spoken). "
                    "Return ONLY the plain transcript text with no commentary or timestamps."
                )
            },
        ]
        return _call_gemini_rest(cfg, parts, expect_json=False, temperature=0.0)

    if cfg.provider in ("openai", "groq"):
        if not cfg.api_key:
            raise AIProviderError(f"{cfg.provider.title()} API key is missing.", status_code=401, provider=cfg.provider)
        base_url = cfg.base_url or PROVIDER_CATALOG[cfg.provider].get("base_url")
        client_kwargs: Dict[str, Any] = {"api_key": cfg.api_key, "timeout": 75.0}
        if base_url:
            client_kwargs["base_url"] = base_url
        client = OpenAI(**client_kwargs)
        whisper_model = "whisper-large-v3-turbo" if cfg.provider == "groq" else "whisper-1"
        try:
            transcript_resp = client.audio.transcriptions.create(
                model=whisper_model,
                file=(filename or "recording.webm", audio_bytes, mime_type or "audio/webm"),
            )
            text = (getattr(transcript_resp, "text", None) or "").strip()
            if not text:
                raise AIProviderError("No speech detected in the audio recording.", status_code=400, provider=cfg.provider)
            return text
        except AuthenticationError as exc:
            raise AIProviderError(f"Invalid {cfg.provider.title()} API key.", status_code=401, provider=cfg.provider) from exc
        except RateLimitError as exc:
            raise AIProviderError(f"{cfg.provider.title()} transcription quota exceeded.", status_code=429, provider=cfg.provider) from exc
        except Exception as exc:
            raise AIProviderError(f"Audio transcription failed: {exc}", status_code=502, provider=cfg.provider) from exc

    raise AIProviderError(
        f"Provider '{cfg.provider}' does not support audio transcription. Use Gemini, OpenAI, Groq, or Chrome/Edge live mic dictation.",
        status_code=400,
        provider=cfg.provider,
    )


# ---------------------------------------------------------------------------
# Explicit Offline Demo Fallback Implementations (only invoked when DEMO_MODE=True)
# ---------------------------------------------------------------------------

def _demo_analyze_resume(extracted_text: str) -> Dict[str, Any]:
    text_lower = (extracted_text or "").lower()
    found_langs = [l for l in KNOWN_LANGUAGES if re.search(rf"\b{re.escape(l.lower())}\b", text_lower)]
    found_frameworks = [f for f in KNOWN_FRAMEWORKS if f.lower() in text_lower]
    found_skills = [s for s in KNOWN_SKILLS if s.lower() in text_lower]
    all_skills = list(dict.fromkeys(found_langs + found_frameworks + found_skills)) or ["Problem Solving", "Communication"]

    education = (
        "Bachelor's / Technical Degree detected"
        if any(k in text_lower for k in ["b.tech", "b.sc", "bachelor", "university", "college", "degree", "m.sc", "master"])
        else "Education details not explicitly parsed — consider adding a dedicated Education section."
    )
    lines = [ln.strip() for ln in (extracted_text or "").splitlines() if ln.strip()]
    project_lines = [ln for ln in lines if any(k in ln.lower() for k in ["project", "built", "developed", "app", "platform", "system"])][:4]
    if not project_lines:
        project_lines = ["Highlight 2-3 key projects with measurable impact and tech stack."]

    word_count = len((extracted_text or "").split())
    has_metrics = bool(re.search(r"\b\d+%|\b\d+x\b|\b\d+\+", extracted_text or ""))
    score = min(max(55 + min(len(all_skills) * 3, 25) + (8 if word_count >= 150 else 0) + (7 if has_metrics else 0) + (5 if found_frameworks else 0), 45), 96)
    missing_skills = [s for s in ["Docker", "CI/CD", "Unit Testing", "System Design", "AWS", "TypeScript", "SQL"] if s not in all_skills][:4]

    return {
        "overall_score": score,
        "skills": all_skills[:12],
        "programming_languages": found_langs[:8],
        "frameworks": found_frameworks[:8],
        "experience_summary": f"[Demo Mode] Parsed {word_count} words with {len(all_skills)} identified competencies.",
        "education": education,
        "projects": project_lines,
        "strengths": [f"Detected experience with {', '.join(all_skills[:4])}"],
        "weaknesses": ["[Demo Mode] Add an AI key in Settings for deep semantic resume critique."],
        "missing_skills": missing_skills,
        "suggestions": [
            "Start bullet points with strong action verbs and measurable outcomes.",
            "Configure a Gemini, OpenAI, or Groq API key in Settings for tailored AI resume feedback.",
        ],
        "recommended_topics": (missing_skills[:2] + ["System Design & Scalability", "Behavioral STAR Stories"])[:5],
    }


def _demo_generate_interview_questions(
    interview_type: str,
    job_role: str,
    experience_level: str,
    question_count: int,
    resume_text: Optional[str],
) -> List[Dict[str, Any]]:
    tech_bank = [
        {
            "question": f"As a {experience_level} {job_role}, how do you design a scalable REST API that handles high concurrent traffic without degrading latency?",
            "category": "System Design",
            "difficulty": "Medium" if experience_level != "Senior" else "Hard",
            "expected_concepts": ["caching", "rate limiting", "database indexing", "load balancing", "async"],
        },
        {
            "question": "Explain the difference between authentication and authorization. How would you securely implement JWT-based auth in a web application?",
            "category": "Security & Backend",
            "difficulty": "Medium",
            "expected_concepts": ["jwt", "hashing", "expiration", "refresh token", "rbac", "https"],
        },
        {
            "question": "How do you diagnose and fix a slow database query in production? Walk through your step-by-step approach.",
            "category": "Databases",
            "difficulty": "Medium",
            "expected_concepts": ["explain", "index", "n+1", "query plan", "pagination", "caching"],
        },
        {
            "question": "Describe a time you had to optimize an algorithm or data structure to improve time or space complexity.",
            "category": "Algorithms & DSA",
            "difficulty": "Medium",
            "expected_concepts": ["big o", "hash map", "time complexity", "space complexity", "trade-off"],
        },
        {
            "question": "How do you structure automated testing (unit, integration, end-to-end) in a CI/CD pipeline to ship confidently?",
            "category": "Testing & DevOps",
            "difficulty": "Medium",
            "expected_concepts": ["unit test", "integration", "mocking", "ci/cd", "coverage"],
        },
    ]
    hr_bank = [
        {
            "question": "Tell me about yourself and what motivates you to pursue this role.",
            "category": "Introduction & Motivation",
            "difficulty": "Easy",
            "expected_concepts": ["background", "experience", "motivation", "alignment", "impact"],
        },
        {
            "question": "Describe a challenging technical or team conflict you faced. How did you resolve it and what was the outcome?",
            "category": "Conflict Resolution (STAR)",
            "difficulty": "Medium",
            "expected_concepts": ["situation", "task", "action", "result", "communication"],
        },
        {
            "question": "Tell me about a time you missed a deadline or made a mistake in production. How did you handle it?",
            "category": "Accountability & Growth",
            "difficulty": "Medium",
            "expected_concepts": ["ownership", "root cause", "communication", "fix", "lesson learned"],
        },
        {
            "question": "How do you prioritize competing tasks when multiple stakeholders mark their requests as urgent?",
            "category": "Prioritization",
            "difficulty": "Medium",
            "expected_concepts": ["impact", "urgency", "stakeholder", "trade-offs", "deadline"],
        },
        {
            "question": "Describe a project you are most proud of. What was your specific contribution and what would you do differently today?",
            "category": "Ownership & Reflection",
            "difficulty": "Medium",
            "expected_concepts": ["ownership", "architecture", "metrics", "reflection", "impact"],
        },
    ]
    if interview_type == "hr":
        pool = hr_bank
    elif interview_type in ("mixed", "voice"):
        pool = [q for pair in zip(tech_bank, hr_bank) for q in pair]
    elif interview_type == "resume_based" and resume_text:
        analysis = _demo_analyze_resume(resume_text)
        skills = analysis.get("skills", ["your primary stack"])[:2]
        pool = [
            {
                "question": f"Your resume mentions {s}. Walk through a real problem you solved using {s}.",
                "category": f"Resume Deep Dive ({s})",
                "difficulty": "Medium",
                "expected_concepts": [s.lower(), "architecture", "challenge", "solution", "impact"],
            }
            for s in skills
        ] + tech_bank
    else:
        pool = tech_bank
    return pool[:question_count]


def _demo_evaluate_answer(
    question: str,
    expected_concepts: List[str],
    user_answer: str,
    answer_type: str,
    audio_duration_seconds: float,
) -> Dict[str, Any]:
    answer_lower = (user_answer or "").strip().lower()
    words = re.findall(r"\b\w+\b", answer_lower)
    word_count = len(words)
    found_fillers = _detect_fillers_in_text(answer_lower)
    matched = [c for c in expected_concepts if c.lower() in answer_lower]
    missing = [c for c in expected_concepts if c.lower() not in answer_lower]
    ratio = (len(matched) / len(expected_concepts)) if expected_concepts else 0.7

    correctness = round(min(10.0, max(2.0, 4.0 + ratio * 5.5 + (0.5 if word_count >= 25 else 0))), 1)
    depth = round(min(10.0, max(2.0, (3.0 if word_count < 10 else 6.0 if word_count < 40 else 8.2) * 0.7 + ratio * 3.0)), 1)
    clarity = round(min(10.0, max(3.0, 8.2 - len(found_fillers) * 0.5 + (0.8 if word_count >= 25 else -1.5))), 1)
    confidence = round(min(10.0, max(3.5, 8.5 - len(found_fillers) * 0.6 - (1.5 if word_count < 15 else 0))), 1)
    professionalism = round(min(10.0, max(5.0, 8.8 - len(found_fillers) * 0.3)), 1)
    grammar_score = round(min(10.0, max(4.5, 8.6 - (1.5 if word_count < 10 else 0))), 1)
    overall = round(correctness * 0.3 + depth * 0.25 + clarity * 0.2 + confidence * 0.15 + professionalism * 0.1, 1)

    return {
        "score": overall,
        "correctness": correctness,
        "technical_depth": depth,
        "clarity": clarity,
        "confidence": confidence,
        "professionalism": professionalism,
        "grammar_score": grammar_score,
        "strengths": [f"Covered concepts: {', '.join(matched[:4])}"] if matched else ["Attempted to answer directly"],
        "weaknesses": [f"Missed concepts: {', '.join(missing[:3])}"] if missing else ["[Demo Mode] Add an AI key for deep semantic grading"],
        "missing_points": missing,
        "filler_words": found_fillers,
        "ideal_answer": f"[Demo Mode] Address {', '.join(expected_concepts[:4]) or 'core concepts'} with concrete trade-offs and measurable impact.",
        "improvement_tip": "Configure an AI API key in Settings for detailed AI-powered feedback.",
    }


def _demo_final_report_narrative(
    job_role: str,
    interview_type: str,
    questions_and_evals: List[Dict[str, Any]],
    avg_score: float,
    avg_tech: float,
    avg_comm: float,
    avg_prob: float,
    avg_conf: float,
    well: List[str],
    poor: List[str],
) -> Dict[str, Any]:
    all_strengths, all_weaknesses, all_missing = [], [], []
    for item in questions_and_evals:
        all_strengths.extend(item["eval"].strengths or [])
        all_weaknesses.extend(item["eval"].weaknesses or [])
        all_missing.extend(item["eval"].missing_points or [])
    rec = list(dict.fromkeys(all_missing))[:5] or ["System Design", "STAR Method"]
    return {
        "overall_score": avg_score,
        "technical_knowledge": avg_tech,
        "communication": avg_comm,
        "problem_solving": avg_prob,
        "confidence": avg_conf,
        "answer_quality": avg_score,
        "strengths": list(dict.fromkeys(all_strengths))[:4] or ["Completed mock interview"],
        "weaknesses": list(dict.fromkeys(all_weaknesses))[:4] or ["Expand depth and examples"],
        "questions_answered_well": well,
        "questions_answered_poorly": poor,
        "recommended_topics": rec,
        "personalized_improvement_plan": [
            f"Review missing concepts: {', '.join(rec[:3])}.",
            "Connect an AI key in Settings for personalized coaching plans.",
        ],
        "ai_final_feedback": f"[Demo Mode] Completed {interview_type} interview for {job_role} with {avg_score}/100.",
    }


def _demo_generate_quiz(topic: str, category: str, difficulty: str, count: int) -> Dict[str, Any]:
    raise AIProviderError(
        "Custom AI quiz generation requires a live AI API key. Please add your Gemini, OpenAI, or Groq API key in Settings.",
        status_code=503,
        provider="demo",
    )
