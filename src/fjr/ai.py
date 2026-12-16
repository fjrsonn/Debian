"""Small API chat client for OpenAI-compatible and Anthropic providers."""
from __future__ import annotations

import argparse
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

from . import config
from .layouts import get_layout

PROVIDERS = {
    "groq": ("GROQ_API_KEY", "https://api.groq.com/openai/v1/chat/completions", "openai/gpt-oss-20b", "groq"),
    "grok": ("XAI_API_KEY", "https://api.x.ai/v1/chat/completions", "grok-4.3", "openai"),
    "openai": ("OPENAI_API_KEY", "https://api.openai.com/v1/chat/completions", "gpt-4o-mini", "openai"),
    "claude": ("ANTHROPIC_API_KEY", "https://api.anthropic.com/v1/messages", "claude-haiku-4-5-20251001", "anthropic"),
    "custom": ("FJR_API_KEY", "", "", "openai"),
}


def _int_setting(name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(os.environ.get(name, str(default)))
    except ValueError:
        return default
    return min(maximum, max(minimum, value))


def _chat_limits(provider: str) -> tuple[int, int, int]:
    messages = _int_setting("FJR_HISTORY_MESSAGES", 8, 2, 100)
    context = _int_setting("FJR_CONTEXT_TOKENS", 3500, 256, 100000)
    output = _int_setting("FJR_MAX_OUTPUT_TOKENS", 800, 64, 32000)
    if provider == "groq":
        # Keep older .env values within the published free-plan per-minute budget.
        return min(messages, 8), min(context, 5500), min(output, 800)
    return messages, context, output


def history_path(layout_id: str) -> Path:
    return config.data_dir() / "history" / f"{layout_id}.json"


def _request(provider: str, system: str, messages: list[dict]) -> str:
    key_name, endpoint, default_model, kind = PROVIDERS[provider]
    api_key = os.environ.get(key_name, "")
    if not api_key:
        raise RuntimeError(f"Chave ausente ({key_name}). Edite {config.env_file()} e reinicie o chat.")
    model = os.environ.get(f"FJR_{provider.upper()}_MODEL", default_model)
    if provider == "custom":
        endpoint = os.environ.get("FJR_API_BASE_URL", "").rstrip("/") + "/chat/completions"
        model = os.environ.get("FJR_CUSTOM_MODEL", "")
        if endpoint == "/chat/completions" or not model:
            raise RuntimeError("Configure FJR_API_BASE_URL e FJR_CUSTOM_MODEL no .env")
    if kind == "anthropic":
        body = {"model": model, "max_tokens": _int_setting("FJR_MAX_OUTPUT_TOKENS", 1200, 64, 32000),
                "system": system, "messages": messages}
        headers = {"x-api-key": api_key, "anthropic-version": "2023-06-01"}
        url = endpoint
    elif kind == "groq":
        _, _, output_limit = _chat_limits(provider)
        body = {"model": model, "max_completion_tokens": output_limit,
                "messages": [{"role": "system", "content": system}, *messages]}
        headers = {"Authorization": f"Bearer {api_key}"}
        url = endpoint
    else:
        body = {"model": model, "max_tokens": _int_setting("FJR_MAX_OUTPUT_TOKENS", 1200, 64, 32000),
                "messages": [{"role": "system", "content": system}, *messages]}
        headers = {"Authorization": f"Bearer {api_key}"}
        url = endpoint
    request = urllib.request.Request(url, data=json.dumps(body).encode(), headers={
        "Content-Type": "application/json", **headers
    }, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            result = json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read(1200).decode("utf-8", "replace")
        if exc.code == 429 and provider == "groq":
            raise RuntimeError(f"Limite gratuito da Groq atingido. Aguarde e tente novamente. Detalhe: {detail}") from exc
        raise RuntimeError(f"API respondeu HTTP {exc.code}: {detail}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"Falha de conexao com o provedor: {exc}") from exc
    if kind == "anthropic":
        return "\n".join(part.get("text", "") for part in result.get("content", []))
    return result["choices"][0]["message"]["content"]


def _trim(messages: list[dict], max_messages: int, max_context_tokens: int = 3500) -> list[dict]:
    # Without tokenizer dependencies, allow at most one character per budgeted token.
    selected = [dict(message) for message in messages[-max_messages:]]
    char_budget = max(1024, max_context_tokens)
    for message in selected:
        content = str(message.get("content", ""))
        if len(content) > char_budget:
            message["content"] = content[-char_budget:]
    while selected and sum(len(str(item.get("content", ""))) for item in selected) > char_budget:
        selected.pop(0)
    if selected and selected[0].get("role") == "assistant":
        selected.pop(0)
    return selected


def run_chat(layout_id: str) -> None:
    config.load_env()
    config.ensure_user_dirs()
    layout = get_layout(layout_id)
    print(f"FJR IA | Perfil: {layout['name']} | /sair encerra | /limpar apaga o historico")
    print("O historico deste perfil e enviado ao provedor configurado.")
    provider_names = list(PROVIDERS)
    print("\nProvedor API: 1) Groq (padrao/free tier)  2) Grok  3) OpenAI  4) Claude  5) endpoint compativel")
    selection = input("Escolha [padrao 1]: ").strip()
    index = int(selection) - 1 if selection.isdigit() else 0
    provider = provider_names[index] if 0 <= index < len(provider_names) else "groq"
    key_name = PROVIDERS[provider][0]
    if not os.environ.get(key_name):
        print(f"A chave {key_name} do provedor {provider} ainda nao esta configurada.")
        answer = input("Deseja abrir agora a configuracao da API? [s/N] ").strip().lower()
        if answer in ("s", "sim"):
            from .cli import _configure
            _configure()
            config.load_env()
        if not os.environ.get(key_name):
            print(f"Edite {config.env_file()} e defina {key_name}; depois reinicie o laboratorio.")
            print("O arquivo deve ter permissao privada (600).")
            input("Pressione Enter para voltar ao shell...")
            return
    path = history_path(layout_id)
    try:
        messages = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    except (OSError, json.JSONDecodeError):
        messages = []
    if not isinstance(messages, list) or any(
        not isinstance(message, dict) or message.get("role") not in ("user", "assistant")
        or not isinstance(message.get("content"), str) for message in messages
    ):
        messages = []
    system = layout["system_prompt"] + "\n\nPerfil de laboratorio: " + layout["name"] + ". " + layout["description"]
    max_messages, context_tokens, _ = _chat_limits(provider)
    while True:
        try:
            prompt = input("\nvoce> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if prompt == "/sair":
            return
        if prompt == "/limpar":
            messages = []
            path.unlink(missing_ok=True)
            print("Historico removido.")
            continue
        if not prompt:
            continue
        candidate = _trim([*messages, {"role": "user", "content": prompt}], max_messages, context_tokens)
        try:
            answer = _request(provider, system, candidate)
        except (RuntimeError, KeyError, ValueError) as exc:
            print(f"Erro IA: {exc}")
            continue
        print(f"\nIA> {answer}")
        messages = _trim([*candidate, {"role": "assistant", "content": answer}], max_messages, context_tokens)
        path.write_text(json.dumps(messages, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        path.chmod(0o600)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--layout", required=True)
    layout_id = parser.parse_args().layout
    from .cli import _choose_ai
    _choose_ai(get_layout(layout_id))
