# Copyright (c) 2026 William Minchin
from __future__ import annotations

from markdown_it import MarkdownIt

from minchin.md_it.beancount import beancount_plugin

BLOCK = """2024-01-01 * "Shop" "Milk"
  Assets:Cash:CAD  -5 CAD
  Expenses:Food"""


def _md() -> MarkdownIt:
    return MarkdownIt("commonmark").use(beancount_plugin)


def test_beancount_fence_becomes_a_register():
    html = _md().render(f"```beancount\n{BLOCK}\n```\n")
    assert '<div class="bc-block">' in html
    assert '<span class="bc-title-account">Assets:Cash:CAD</span>' in html
    assert "<pre>" not in html


def test_bean_alias_is_supported():
    html = _md().render(f"```bean\n{BLOCK}\n```\n")
    assert '<div class="bc-block">' in html


def test_other_fences_and_markdown_are_untouched():
    html = _md().render("Some *text*\n\n```python\nx = 1\n```\n")
    assert "<em>text</em>" in html
    assert '<pre><code class="language-python">x = 1' in html
    assert "bc-block" not in html


def test_register_inside_a_list_item_still_renders():
    html = _md().render(
        f"- item\n\n  ```beancount\n  {BLOCK.replace(chr(10), chr(10) + '  ')}\n  ```\n"
    )
    assert '<div class="bc-block">' in html
