"""Prompts are files in llm/prompts/*.md, never strings in code.

File format:
    ---
    version: 1
    ---
    # system
    You write SQL for $dialect ...
    # user
    $question

Placeholders use $name (string.Template), so SQL braces need no escaping.
Values are inserted as plain text; callers must treat them as untrusted data.
"""

import re
from dataclasses import dataclass
from pathlib import Path
from string import Template

from erp_ask.llm.client import ChatMessage, Role

PROMPTS_DIR = Path(__file__).parent / "prompts"
_FRONT = re.compile(r"\A---\n(?P<meta>.*?)\n---\n(?P<body>.*)\Z", re.DOTALL)
_SECTION = re.compile(r"^# (system|user|assistant)\s*$", re.MULTILINE)


@dataclass(frozen=True)
class PromptTemplate:
    name: str
    version: str
    sections: tuple[tuple[Role, Template], ...]

    def render(self, **values: str) -> tuple[ChatMessage, ...]:
        return tuple(
            ChatMessage(role=role, content=tpl.substitute(values).strip())
            for role, tpl in self.sections
        )


def parse_prompt(name: str, text: str) -> PromptTemplate:
    match = _FRONT.match(text)
    if match is None:
        raise ValueError(f"Prompt {name!r} needs a '---' front matter block with a version")
    meta = dict(line.split(":", 1) for line in match["meta"].splitlines() if ":" in line)
    version = meta.get("version", "").strip()
    if not version:
        raise ValueError(f"Prompt {name!r} has no version")
    parts = _SECTION.split(match["body"])[1:]  # [role, text, role, text, ...]
    sections: list[tuple[Role, Template]] = []
    for role, body in zip(parts[::2], parts[1::2], strict=True):
        sections.append((role, Template(body)))  # type: ignore[arg-type]
    if not sections:
        raise ValueError(f"Prompt {name!r} has no '# system' / '# user' sections")
    return PromptTemplate(name=name, version=version, sections=tuple(sections))


def load_prompt(name: str, directory: Path = PROMPTS_DIR) -> PromptTemplate:
    return parse_prompt(name, (directory / f"{name}.md").read_text(encoding="utf-8"))
