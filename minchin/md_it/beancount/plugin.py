# Copyright (c) 2026 William Minchin
"""
Markdown-It plugin that draws ``beancount`` / ``bean`` fenced blocks as
checkbook-style registers.

The block is replaced before the renderer sees it, so the reader's own fence
renderer (which would syntax-highlight the code) never runs for these blocks.
"""

from __future__ import annotations

from markdown_it import MarkdownIt
from markdown_it.rules_core import StateCore

from .parse import parse_block
from .render import render_register

__all__ = ["beancount_plugin"]

BEANCOUNT_LANGUAGES = frozenset({"beancount", "bean"})


def _registers_rule(state: StateCore) -> None:
    for token in state.tokens:
        if token.type != "fence":
            continue
        words = token.info.strip().split(maxsplit=1)
        if not words or words[0] not in BEANCOUNT_LANGUAGES:
            continue
        # Turn the fence into a raw HTML block. The renderer writes its content as-is.
        token.type = "html_block"
        token.tag = ""
        token.nesting = 0
        token.block = True
        token.info = ""
        token.markup = ""
        token.content = render_register(parse_block(token.content))


def beancount_plugin(md: MarkdownIt) -> None:
    """Adds beancount register rendering to a Markdown-It instance."""
    md.core.ruler.after("block", "beancount_registers", _registers_rule)
