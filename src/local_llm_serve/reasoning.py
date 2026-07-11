"""llama-server の reasoning / thinking 制御。"""

from __future__ import annotations


def append_llama_reasoning_budget(
    llama_server_extra_args: list[str],
    reasoning_budget: int | None,
) -> list[str]:
    """profiles.yaml の llama_server_extra_args に --reasoning-budget 等を付与する。"""
    extra = list(llama_server_extra_args)
    if reasoning_budget is None:
        return extra
    if "--reasoning-budget" not in extra:
        extra.extend(["--reasoning-budget", str(reasoning_budget)])
    if reasoning_budget == 0 and "--chat-template-kwargs" not in extra:
        extra.extend(["--chat-template-kwargs", '{"enable_thinking":false}'])
    return extra
