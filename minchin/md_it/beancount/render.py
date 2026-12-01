# Copyright (c) 2026 William Minchin
"""
Draws parsed transactions as checkbook-style registers, as HTML.

The markup and class names match the Obsidian plugin (beancount-register), so
the same stylesheet rules apply. See ``sample/beancount-register.css``.
"""

from __future__ import annotations

from dataclasses import dataclass
import html
import re

from .parse import ParsedBlock, Posting, Transaction

__all__ = [
    "Register",
    "break_account",
    "group_registers",
    "register_currency",
    "render_register",
]

COLUMNS = ("Date", "Payee", "Account", "Memo", "Debit", "*", "Credit", "Balance")
RIGHT_ALIGNED = frozenset({"Debit", "Credit", "Balance"})

COLUMN_CLASS = {
    "Date": "bc-col-date",
    "Payee": "bc-col-payee",
    "Account": "bc-col-account",
    "Memo": "bc-col-memo",
    "Debit": "bc-col-debit",
    "*": "bc-col-flag",
    "Credit": "bc-col-credit",
    "Balance": "bc-col-balance",
}

_BALANCE_SHEET = re.compile(r"^(Assets|Liabilities)(:|$)")


@dataclass
class Register:
    """One register: the transactions that share an account, drawn from that
    account's side."""

    # The account this register is for; None only for a transaction with no postings.
    account: str | None
    transactions: list[Transaction]


def _is_balance_sheet(account: str) -> bool:
    """Assets and Liabilities are the accounts a register is usually kept for."""
    return _BALANCE_SHEET.match(account) is not None


def group_registers(transactions: list[Transaction]) -> list[Register]:
    """
    Groups transactions into registers. Each register takes the account that
    the most remaining transactions share. On a tie, an Assets or Liabilities
    account wins over one from Expenses, Income or Equity; after that, the
    account that appears first in the file. Transactions with no common account
    become separate registers, one each.
    """
    registers: list[Register] = []
    remaining = list(transactions)
    while remaining:
        first, rest = remaining[0], remaining[1:]
        if not first.postings:
            registers.append(Register(account=None, transactions=[first]))
            remaining = rest
            continue

        # dict keeps insertion order, so the first account to reach the top count
        # wins a tie.
        counts: dict[str, int] = {}
        for txn in remaining:
            for account in dict.fromkeys(p.account for p in txn.postings):
                counts[account] = counts.get(account, 0) + 1

        account = first.postings[0].account
        best = 0
        for candidate, count in counts.items():
            beats_on_tie = (
                count == best
                and _is_balance_sheet(candidate)
                and not _is_balance_sheet(account)
            )
            if count > best or beats_on_tie:
                account = candidate
                best = count

        group = [
            txn for txn in remaining if any(p.account == account for p in txn.postings)
        ]
        grouped_ids = {id(txn) for txn in group}
        registers.append(Register(account=account, transactions=group))
        remaining = [txn for txn in remaining if id(txn) not in grouped_ids]
    return registers


def register_currency(register: Register) -> str | None:
    """
    The currency shown in a register's title bar: the one currency all its
    amounts share. None when they mix currencies or none is known, and each
    amount then shows its own currency.
    """
    currencies: set[str] = set()
    for txn in register.transactions:
        for posting in txn.postings:
            if register.account is not None and posting.account != register.account:
                continue
            if posting.currency is not None:
                currencies.add(posting.currency)
    return next(iter(currencies)) if len(currencies) == 1 else None


def _transaction_rows(
    txn: Transaction, account: str | None
) -> list[tuple[Posting | None, str]]:
    """
    Rows of one transaction. Each posting on the register account gets its own
    row with its amount. When there is one other account, it is shown on every
    row; otherwise the other accounts are paired with the rows in order, and any
    row left without one has no counterpart.
    """
    if account is None:
        if not txn.postings:
            return [(None, "")]
        return [(posting, posting.account) for posting in txn.postings]
    own = [p for p in txn.postings if p.account == account]
    others = [p for p in txn.postings if p.account != account]
    count = max(len(own), len(others), 1)
    return [
        (
            own[i] if i < len(own) else None,
            others[0].account
            if len(others) == 1
            else (others[i].account if i < len(others) else ""),
        )
        for i in range(count)
    ]


def break_account(account: str) -> str:
    """
    An account name with a zero-width space after each colon, so a long name can
    wrap at its segments. Only the Account cell uses it; the title bar does not.
    """
    return account.replace(":", ":\u200b")


def _debit_credit(posting: Posting | None, currency: str | None) -> tuple[str, str]:
    """
    Splits a posting's amount into the Debit and Credit cells, as a bank
    statement does: money going out (a negative amount) is a debit, and money
    coming in (a positive amount) is a credit. Shown as the absolute value. The
    currency is appended only when the title bar does not already show it.
    """
    if posting is None or posting.units is None:
        return "", ""
    negative = posting.units.startswith("-")
    magnitude = posting.units.lstrip("+-")
    if currency is not None:
        text = magnitude
    else:
        text = f"{magnitude} {posting.currency or ''}".strip()
    return (text, "") if negative else ("", text)


def _cell(text: str, cls: str, rowspan: int | None = None) -> str:
    span = f' rowspan="{rowspan}"' if rowspan is not None else ""
    return f'<td class="{cls}"{span}>{html.escape(text)}</td>'


def _draw_register(register: Register) -> str:
    currency = register_currency(register)
    account = register.account
    parts = ['<div class="bc-block">']
    if account is not None or currency is not None:
        parts.append('<div class="bc-title">')
        parts.append(
            f'<span class="bc-title-account">{html.escape(account or "")}</span>'
        )
        parts.append(
            f'<span class="bc-title-currency">{html.escape(currency or "")}</span>'
        )
        parts.append("</div>")

    parts.append('<table class="bc-register"><thead><tr>')
    for name in COLUMNS:
        numeric = " bc-num" if name in RIGHT_ALIGNED else ""
        parts.append(
            f'<th class="{COLUMN_CLASS[name]}{numeric}">{html.escape(name)}</th>'
        )
    parts.append("</tr></thead><tbody>")

    for txn in register.transactions:
        rows = _transaction_rows(txn, account)
        span = len(rows)
        # Counterpart notes have no row of their own, so they go in the footer.
        counterpart_notes = (
            []
            if account is None
            else [p for p in txn.postings if p.account != account and p.note]
        )
        # With notes: row notes go in the Memo cell, and the narration in the footer.
        per_line = bool(counterpart_notes) or any(
            posting is not None and posting.note for posting, _ in rows
        )
        for i, (posting, counterpart) in enumerate(rows):
            parts.append('<tr class="bc-txn-start">' if i == 0 else "<tr>")
            if i == 0:
                parts.append(_cell(txn.date, COLUMN_CLASS["Date"], span))
                parts.append(_cell(txn.payee or "", COLUMN_CLASS["Payee"], span))
            parts.append(_cell(break_account(counterpart), COLUMN_CLASS["Account"]))
            if per_line:
                note = posting.note if posting is not None and posting.note else ""
                parts.append(_cell(note, COLUMN_CLASS["Memo"]))
            elif i == 0:
                # The memo is the transaction's narration, spanned like the payee.
                parts.append(_cell(txn.narration, COLUMN_CLASS["Memo"], span))

            debit, credit = _debit_credit(posting, currency)
            parts.append(_cell(debit, f"bc-num {COLUMN_CLASS['Debit']}"))
            if i == 0:
                # The flag sits between Debit and Credit, so it is spanned here and
                # skipped by the rows below.
                parts.append(_cell(txn.flag, COLUMN_CLASS["*"], span))
            parts.append(_cell(credit, f"bc-num {COLUMN_CLASS['Credit']}"))
            # Balance: deferred. Empty for now.
            parts.append(_cell("", f"bc-num bc-empty {COLUMN_CLASS['Balance']}"))
            parts.append("</tr>")
        if per_line:
            # Footer rows sit under the transaction's rows and span the whole table:
            # the narration, then each counterpart note.
            footer_texts = [
                *([txn.narration] if txn.narration != "" else []),
                *(f"{p.account}: {p.note}" for p in counterpart_notes),
            ]
            for text in footer_texts:
                parts.append(
                    f'<tr class="bc-txn-footer"><td class="{COLUMN_CLASS["Memo"]}" '
                    f'colspan="{len(COLUMNS)}">{html.escape(text)}</td></tr>'
                )

    parts.append("</tbody></table></div>")
    return "".join(parts)


def render_register(parsed: ParsedBlock) -> str:
    """
    Draws a parsed block as one register per account group. Each register has a
    title bar naming its account and, when its amounts share one, its currency.
    Amounts are shown from the register account's side, with the other accounts
    in the Account column. The Balance column is present but left empty until
    balances are computed.
    """
    parts = [
        _draw_register(register) for register in group_registers(parsed.transactions)
    ]

    if parsed.unparsed:
        parts.append('<div class="bc-error"><div>Not shown in the register:</div>')
        for item in parsed.unparsed:
            text = html.escape(item.text.strip())
            parts.append(f"<div>line {item.line + 1}: {text}</div>")
        parts.append("</div>")

    return "".join(parts)
