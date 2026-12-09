"""P0 spike: call each configured model once through the metered chain and show what was stored.

Answers: does Sarvam report `usage`? Are rows priced? Is the estimated flag right?
Run inside the backend container: make spike-usage
"""

import asyncio
from dataclasses import replace

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine

from erp_ask.container import build_container
from erp_ask.domain.errors import DomainError
from erp_ask.llm.prompt_loader import load_prompt
from erp_ask.logging_config import configure_logging
from erp_ask.persistence.tables import llm_calls
from erp_ask.settings import Settings

STEP = "usage_spike"


async def run() -> None:
    settings = Settings()
    configure_logging("WARNING")
    container = build_container(settings)
    prompt = load_prompt("ping")
    roles_by_model = {spec.model: role for role, spec in container.models.roles.items()}
    try:
        for model, role in roles_by_model.items():
            request = container.models.request(role, prompt.render(), prompt.version)
            try:
                response = await container.llm.chat(replace(request, step=STEP))
                usage = "reported" if response.usage else "MISSING (estimated)"
                print(f"{model:<26} via {role:<24} reply={response.content!r:<8} usage {usage}")
            except DomainError as exc:
                print(f"{model:<26} via {role:<24} FAILED: {exc.message}")
        await print_stored(container.app_db, len(roles_by_model))
    finally:
        await container.aclose()


async def print_stored(engine: AsyncEngine, limit: int) -> None:
    c = llm_calls.c
    query = (
        select(
            c.model,
            c.prompt_tokens,
            c.completion_tokens,
            c.cached_tokens,
            c.reasoning_tokens,
            c.tokens_estimated,
            c.cost_inr,
            c.latency_ms,
        )
        .where(c.step == STEP)
        .order_by(c.id.desc())
        .limit(limit)
    )
    async with engine.connect() as conn:
        rows = (await conn.execute(query)).all()
    print("\nStored in llm_calls (newest first):")
    print(f"{'model':<26}{'prompt':>7}{'compl':>7}{'cached':>7}{'reason':>7}", end="")
    print(f"  est   {'cost ₹':>10}{'ms':>6}")
    for r in rows:
        print(
            f"{r.model:<26}{r.prompt_tokens:>7}{r.completion_tokens:>7}{r.cached_tokens:>7}"
            f"{r.reasoning_tokens:>7}  {r.tokens_estimated!s:<5} {r.cost_inr:>10}{r.latency_ms:>6}"
        )


if __name__ == "__main__":
    asyncio.run(run())
