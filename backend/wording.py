"""The policy wording and its numbered sections."""

import re

from backend.models import PolicySection
from backend.seed import DATA


def text() -> str:
    """Return the whole policy wording."""
    return (DATA / "policy_wording.md").read_text(encoding="utf-8")


def sections() -> dict[int, PolicySection]:
    """Return the sections of the wording by number."""
    parts = re.split(r"^## (\d+)\. (.+)$", text(), flags=re.MULTILINE)[1:]
    return {
        int(number): PolicySection(number=int(number), title=title, text=body.strip())
        for number, title, body in zip(
            parts[::3], parts[1::3], parts[2::3], strict=True
        )
    }
