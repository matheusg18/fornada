"""The attendant's system prompt and its version.

The prompt is a Markdown file. Its version is a hash of the content, so any
edit gives a new version and the same text always gives the same one. See the
`prompt-versioning` spec.

Each model call also gets a line with today's date after the prompt
(`date_line`). It is not part of the file, so it does not change the version.
"""

import datetime as dt
import hashlib
from dataclasses import dataclass
from importlib.resources import files

PROMPT_FILE = "prompts/system.md"
VERSION_PREFIX = "sha256:"
VERSION_DIGITS = 12

# Monday first, as `date.weekday()` counts. A fixed table, not the OS locale,
# which the container does not set.
WEEKDAYS = (
    "segunda-feira",
    "terça-feira",
    "quarta-feira",
    "quinta-feira",
    "sexta-feira",
    "sábado",
    "domingo",
)


@dataclass(frozen=True)
class SystemPrompt:
    text: str
    version: str


def prompt_version(text: str) -> str:
    return VERSION_PREFIX + hashlib.sha256(text.encode("utf-8")).hexdigest()[:VERSION_DIGITS]


def load_system_prompt(source: str | None = None) -> SystemPrompt:
    """Load the prompt from the package file, or from `source` text (tests)."""
    if source is None:
        source = (files(__package__) / PROMPT_FILE).read_text(encoding="utf-8")
    # The hash covers exactly what the model sees, whatever the file's line endings.
    text = source.replace("\r\n", "\n")
    return SystemPrompt(text=text, version=prompt_version(text))


def date_line(today: dt.date) -> str:
    """Today's date for the model, in Brazilian Portuguese: "Hoje é segunda-feira, 09/03/2026."."""
    return f"Hoje é {WEEKDAYS[today.weekday()]}, {today:%d/%m/%Y}."
