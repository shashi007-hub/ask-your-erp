import pytest

from erp_ask.llm.prompt_loader import load_prompt, parse_prompt


def test_prompt_file_renders_messages_with_version() -> None:
    prompt = parse_prompt(
        "t", "---\nversion: 2\n---\n# system\nSQL for $dialect.\n# user\n$question {x}\n"
    )
    messages = prompt.render(dialect="postgres", question="Late suppliers?")
    assert prompt.version == "2"
    assert [(m.role, m.content) for m in messages] == [
        ("system", "SQL for postgres."),
        ("user", "Late suppliers? {x}"),  # braces untouched: SQL-safe
    ]


def test_prompt_without_version_is_rejected() -> None:
    with pytest.raises(ValueError, match="front matter"):
        parse_prompt("t", "# user\nhi\n")


def test_shipped_prompts_load() -> None:
    assert load_prompt("ping").version == "1"
