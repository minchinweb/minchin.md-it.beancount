# Copyright (c) 2026 William Minchin
"""
Parses the body of a ``beancount`` / ``bean`` fenced block into transactions.

Each entry (a column-0 line plus the indented lines under it) is loaded on its
own with the official ``beancount`` package, so one broken entry does not hide
the others. Entries that are not transactions, or fail to load, are reported in
``unparsed``.

Missing amounts are filled in by Beancount's own booking step, so they match
what Beancount itself would report.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re

from beancount import loader
from beancount.core import data
from beancount.core.number import MISSING
from beancount.parser import parser

__all__ = ["ParsedBlock", "Posting", "Transaction", "Unparsed", "parse_block"]


@dataclass(frozen=True)
class Posting:
    account: str
    # Amount as written (e.g. "-200.00"), or None when Beancount cannot infer it.
    units: str | None
    currency: str | None
    # The ``;`` comment at the end of the posting's line; None when there is none.
    note: str | None = None


@dataclass(frozen=True)
class Transaction:
    # YYYY-MM-DD, as written in the file.
    date: str
    # "*", "!", or "" when the header has no flag.
    flag: str
    # First quoted string when there are two; otherwise None.
    payee: str | None
    narration: str
    tags: list[str]
    links: list[str]
    postings: list[Posting]
    # 0-based line of the header within the block body.
    line: int


@dataclass(frozen=True)
class Unparsed:
    line: int
    text: str


@dataclass
class ParsedBlock:
    transactions: list[Transaction] = field(default_factory=list)
    unparsed: list[Unparsed] = field(default_factory=list)


@dataclass
class _Entry:
    # 0-based line of the entry's first line within the block body.
    line: int
    lines: list[str]


def _split_entries(lines: list[str]) -> list[_Entry]:
    """Groups body lines into entries. Blank and ``;`` comment lines end an
    entry without starting one."""
    entries: list[_Entry] = []
    current: _Entry | None = None
    for index, raw in enumerate(lines):
        line = raw.rstrip("\r")
        if line.strip() == "":
            current = None
            continue
        if line.lstrip().startswith(";"):
            # An indented comment belongs to the entry above it; a column-0 one
            # ends that entry.
            if current is not None and line[:1].isspace():
                current.lines.append(line)
            else:
                current = None
            continue
        if not line[:1].isspace() or current is None:
            # A column-0 line starts an entry. An indented line with no entry
            # open is kept as its own entry, so it is reported rather than dropped.
            current = _Entry(line=index, lines=[line])
            entries.append(current)
            continue
        current.lines.append(line)
    return entries


# An indented line that starts an account, optionally after a ``*`` or ``!`` flag.
# Posting metadata starts lowercase, so it does not match.
_POSTING_LINE = re.compile(r"^\s+(?:[*!]\s+)?[A-Z]")


def _posting_notes(lines: list[str], posting_count: int) -> list[str | None] | None:
    """
    The ``;`` comment on each posting line of an entry, in order. None when the
    posting lines do not match the parsed postings one for one, so no note is
    ever attached to the wrong posting.
    """
    notes: list[str | None] = []
    for line in lines[1:]:
        if not _POSTING_LINE.match(line):
            continue
        at = line.find(";")
        note = line[at + 1 :].strip() if at != -1 else ""
        notes.append(note or None)
    return notes if len(notes) == posting_count else None


def _amount_parts(units) -> tuple[str | None, str | None]:
    if units is MISSING or units is None or units.number is None:
        return None, None
    # format(..., "f") keeps the written precision and avoids exponent notation.
    return format(units.number, "f"), units.currency


def _to_transaction(
    txn: data.Transaction, line: int, notes: list[str | None] | None
) -> Transaction:
    postings = []
    for i, posting in enumerate(txn.postings):
        units, currency = _amount_parts(posting.units)
        postings.append(
            Posting(
                account=posting.account,
                units=units,
                currency=currency,
                note=notes[i] if notes is not None else None,
            )
        )
    return Transaction(
        date=txn.date.isoformat(),
        flag=txn.flag or "",
        payee=txn.payee,
        narration=txn.narration or "",
        tags=sorted(txn.tags or []),
        links=sorted(txn.links or []),
        postings=postings,
        line=line,
    )


def _load_entry(text: str) -> tuple[list, str | None]:
    """
    Loads one entry. Returns its directives, or the first syntax error (if any).

    The raw parse decides whether the entry is broken. Booking then fills in
    missing amounts, but its errors (unknown accounts, unbalanced transactions,
    more than one missing amount) do not hide the entry: the raw one is used
    when booking gives nothing back.
    """
    raw, parse_errors, _ = parser.parse_string(text)
    if parse_errors:
        return [], str(parse_errors[0].message)
    booked, _, _ = loader.load_string(text)
    return booked or raw, None


def parse_block(body: str) -> ParsedBlock:
    """Parses a fenced block's body into transactions, and notes what could not
    be shown."""
    result = ParsedBlock()
    for entry in _split_entries(body.split("\n")):
        directives, reason = _load_entry("\n".join(entry.lines))
        if reason is not None:
            result.unparsed.append(
                Unparsed(entry.line, f"{entry.lines[0]}  ({reason or 'parse error'})")
            )
            continue
        for directive in directives:
            if isinstance(directive, data.Transaction):
                notes = _posting_notes(entry.lines, len(directive.postings))
                result.transactions.append(
                    _to_transaction(directive, entry.line, notes)
                )
            else:
                # Other directives (open, close, balance, ...) are not shown in the
                # register.
                result.unparsed.append(Unparsed(entry.line, entry.lines[0]))
    return result
