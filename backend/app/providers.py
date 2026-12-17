import os
import httpx
from .config import ALLOW_PAID_MODELS

class ProviderError(Exception):
    pass

def key(name):
    return os.getenv(name, "").strip()

async def openai_compatible(base_url, api_key, model, messages):
    if not api_key:
        raise ProviderError("API key belum dikonfigurasi.")
    async with httpx.AsyncClient(timeout=90) as client:
        r = await client.post(base_url.rstrip("/") + "/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={"model": model, "messages": messages, "temperature": 0.6})
    if r.status_code >= 400:
        raise ProviderError(f"Provider error {r.status_code}: {r.text[:300]}")
    try:
        return r.json()["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise ProviderError("Format jawaban provider tidak dikenali.")

async def call_anthropic(messages):
    api_key = key("ANTHROPIC_API_KEY")
    if not api_key: raise ProviderError("ANTHROPIC_API_KEY belum diatur.")
    system = "\n".join(m["content"] for m in messages if m["role"] == "system")
    user_msgs = [{"role":m["role"],"content":m["content"]} for m in messages if m["role"] != "system"]
    payload = {"model":os.getenv("ANTHROPIC_MODEL","claude-3-5-haiku-latest"),"max_tokens":1200,"messages":user_msgs}
    if system: payload["system"] = system
    async with httpx.AsyncClient(timeout=90) as client:
        r = await client.post("https://api.anthropic.com/v1/messages",
            headers={"x-api-key":api_key,"anthropic-version":"2023-06-01","content-type":"application/json"},json=payload)
    if r.status_code >= 400: raise ProviderError(f"Anthropic error {r.status_code}: {r.text[:300]}")
    return "".join(x.get("text","") for x in r.json().get("content",[]) if x.get("type")=="text")

async def call_gemini(messages):
    api_key = key("GEMINI_API_KEY")
    if not api_key: raise ProviderError("GEMINI_API_KEY belum diatur.")
    model = os.getenv("GEMINI_MODEL","gemini-2.0-flash")
    system = "\n".join(m["content"] for m in messages if m["role"] == "system")
    contents = [{"role":"model" if m["role"]=="assistant" else "user","parts":[{"text":m["content"]}]}
                for m in messages if m["role"] != "system"]
    payload = {"contents":contents}
    if system: payload["systemInstruction"] = {"parts":[{"text":system}]}
    async with httpx.AsyncClient(timeout=90) as client:
        r = await client.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}",json=payload)
    if r.status_code >= 400: raise ProviderError(f"Gemini error {r.status_code}: {r.text[:300]}")
    try: return r.json()["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError,IndexError,TypeError): raise ProviderError("Format jawaban Gemini tidak dikenali.")

async def generate(messages, prefer_paid=False, provider="auto"):
    if prefer_paid and not ALLOW_PAID_MODELS:
        raise ProviderError("Model berbayar dinonaktifkan di backend.")
    if provider == "auto":
        model = os.getenv("FREE_MODEL","").strip()
        if model and key("OPENROUTER_API_KEY"):
            try:
                answer = await openai_compatible("https://openrouter.ai/api/v1",key("OPENROUTER_API_KEY"),model,messages)
                return answer, f"OpenRouter / {model}"
            except Exception as e:
                fallback_error = str(e)
        else:
            fallback_error = "OpenRouter key/model belum diatur."
        if key("GROQ_API_KEY"):
            try: return await openai_compatible("https://api.groq.com/openai/v1",key("GROQ_API_KEY"),os.getenv("GROQ_MODEL","llama-3.3-70b-versatile"),messages), "Groq (cek kuota/biaya)"
            except Exception: pass
        if key("GEMINI_API_KEY"):
            try: return await call_gemini(messages), "Gemini (cek kuota/biaya)"
            except Exception: pass
        raise ProviderError("Tidak ada provider yang berhasil. " + fallback_error)
    if provider == "openrouter":
        model = os.getenv("PAID_MODEL" if prefer_paid else "FREE_MODEL","").strip()
        if not model: raise ProviderError("Model OpenRouter belum diatur.")
        return await openai_compatible("https://openrouter.ai/api/v1",key("OPENROUTER_API_KEY"),model,messages), "OpenRouter / " + model
    if not ALLOW_PAID_MODELS:
        raise ProviderError("Konektor langsung nonaktif. Aktifkan ALLOW_PAID_MODELS hanya setelah cek biaya.")
    if provider == "groq":
        return await openai_compatible("https://api.groq.com/openai/v1",key("GROQ_API_KEY"),os.getenv("GROQ_MODEL","llama-3.3-70b-versatile"),messages), "Groq direct"
    if provider == "openai":
        return await openai_compatible("https://api.openai.com/v1",key("OPENAI_API_KEY"),os.getenv("OPENAI_MODEL","gpt-4o-mini"),messages), "OpenAI direct"
    if provider == "deepseek":
        return await openai_compatible("https://api.deepseek.com",key("DEEPSEEK_API_KEY"),os.getenv("DEEPSEEK_MODEL","deepseek-chat"),messages), "DeepSeek direct"
    if provider == "anthropic": return await call_anthropic(messages), "Anthropic Claude"
    if provider == "gemini": return await call_gemini(messages), "Google Gemini"
    raise ProviderError("Nama provider tidak didukung.")
