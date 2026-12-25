"""Original worked methods. Inline math is delimited by $ for KaTeX and Obsidian."""

from typing import NamedTuple


class Check(NamedTuple):
    prompt: str
    answer: str
    why: str


class Guide(NamedTuple):
    title: str
    cue: str
    formulas: tuple[str, ...]
    problem: str
    steps: tuple[str, ...]
    trap: str
    check: Check
    aliases: tuple[str, ...] = ()


class Repair(NamedTuple):
    method: str
    step: Check
    hint: str
    reteach: str
    variants: tuple[Check, ...]
