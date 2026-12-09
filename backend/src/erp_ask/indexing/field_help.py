"""Optional grounding: the ERP's own per-field documentation, when the database keeps it.

Odoo stores developer-written help texts in `ir_model_fields`; tables are named after models
(`stock.quant` -> `stock_quant`). Other ERPs simply return nothing. The text is untrusted data:
it is shortened, flattened to one line, and only ever shown to the describer as input.
"""

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

log = structlog.get_logger()
MAX_CHARS = 160

ODOO_HELP_SQL = text("""
    SELECT replace(f.model, '.', '_'), f.name,
           left(regexp_replace(f.help->>'en_US', '\\s+', ' ', 'g'), :max_chars)
    FROM ir_model_fields f
    WHERE f.store AND f.help IS NOT NULL AND f.help->>'en_US' <> ''
""")


async def load_field_help(engine: AsyncEngine) -> dict[tuple[str, str], str]:
    try:
        async with engine.connect() as conn:
            rows = (await conn.execute(ODOO_HELP_SQL, {"max_chars": MAX_CHARS})).all()
    except Exception:  # not Odoo, or not readable: cards fall back to labels and samples
        log.info("field_help_unavailable")
        return {}
    return {(table, column): help_text.strip() for table, column, help_text in rows if help_text}
