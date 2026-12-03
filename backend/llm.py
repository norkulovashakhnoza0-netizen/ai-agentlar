"""Claude API bilan ishlash: har bir agent o'z tizim prompti, modeli va 'effort' darajasi bilan
mustaqil agentlik siklida (tool use loop) ishlaydi."""
import json
from typing import Any, Awaitable, Callable

import anthropic

ToolHandler = Callable[[str, dict], Awaitable[str]]

_client: anthropic.AsyncAnthropic | None = None


def client() -> anthropic.AsyncAnthropic:
    global _client
    if _client is None:
        _client = anthropic.AsyncAnthropic()  # ANTHROPIC_API_KEY yoki `ant auth login` profili
    return _client


def tool(name: str, description: str, props: dict[str, Any], required: list[str] | None = None) -> dict:
    return {
        "name": name,
        "description": description,
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": props,
            "required": required if required is not None else list(props),
            "additionalProperties": False,
        },
    }


async def run_agent(agent: dict, prompt: str, tools: list[dict] | None = None,
                    on_tool: ToolHandler | None = None, max_turns: int = 15) -> str:
    """Agentni ishga tushiradi va yakuniy matnini qaytaradi."""
    messages: list[dict] = [{"role": "user", "content": prompt}]
    texts: list[str] = []
    for _ in range(max_turns):
        kwargs: dict[str, Any] = dict(
            model=agent["model"],
            max_tokens=16000,
            system=agent["system_prompt"],
            messages=messages,
            thinking={"type": "adaptive"},
            output_config={"effort": agent.get("effort") or "medium"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",  # xavfsizlik filtri rad etsa — server o'zi muqobil modelda davom ettiradi
        )
        if tools:
            kwargs["tools"] = tools
        resp = await client().beta.messages.create(**kwargs)

        texts += [b.text for b in resp.content if b.type == "text"]
        if resp.stop_reason == "refusal":
            return "\n".join(texts) + "\n[Model bu so'rovni bajarishdan bosh tortdi]"
        messages.append({"role": "assistant", "content": resp.content})
        if resp.stop_reason == "pause_turn":
            continue
        if resp.stop_reason != "tool_use":
            return "\n".join(texts).strip()

        results = []
        for block in resp.content:
            if block.type != "tool_use":
                continue
            try:
                inp = block.input if isinstance(block.input, dict) else json.loads(block.input)
                out = await on_tool(block.name, inp) if on_tool else "ok"
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": out})
            except Exception as e:  # noqa: BLE001 — xatoni modelga qaytaramiz
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": f"Xato: {e}", "is_error": True})
        messages.append({"role": "user", "content": results})
    return "\n".join(texts).strip()
