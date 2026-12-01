# Copyright (c) 2026 William Minchin
from __future__ import annotations

from minchin.md_it.beancount.parse import parse_block
from minchin.md_it.beancount.render import (
    break_account,
    group_registers,
    register_currency,
    render_register,
)

PARIS = """2024-09-26 * "Airbnb Payments" "Paris Trip" #ParisTrip
  Liabilities:CreditCard:MyBank                    -200 EUR
  Expenses:Travel:Accomodation

2024-09-26 * "Corner Cafe" "Breakfast"
  Assets:PocketCash:EUR                    -0.70 EUR
  Expenses:Travel:Food"""


def test_paris_sample_makes_two_registers():
    registers = group_registers(parse_block(PARIS).transactions)
    assert [r.account for r in registers] == [
        "Liabilities:CreditCard:MyBank",
        "Assets:PocketCash:EUR",
    ]


def test_tie_prefers_balance_sheet_account():
    body = """2024-01-01 * "A"
  Expenses:Food  5 CAD
  Assets:Cash:CAD  -5 CAD

2024-01-02 * "B"
  Income:Pay  -5 CAD
  Assets:Cash:CAD  5 CAD"""
    registers = group_registers(parse_block(body).transactions)
    assert registers[0].account == "Assets:Cash:CAD"


def test_shared_account_gives_one_register():
    body = """2024-01-01 * "A"
  Assets:Cash:CAD  -5 CAD
  Expenses:Food

2024-01-02 * "B"
  Assets:Cash:CAD  -7 CAD
  Expenses:Fun"""
    registers = group_registers(parse_block(body).transactions)
    assert len(registers) == 1
    assert registers[0].account == "Assets:Cash:CAD"
    assert len(registers[0].transactions) == 2


def test_register_currency_is_shared_currency_or_none():
    registers = group_registers(parse_block(PARIS).transactions)
    assert [register_currency(r) for r in registers] == ["EUR", "EUR"]


def test_negative_is_debit_and_positive_is_credit():
    html = render_register(
        parse_block("""2024-01-01 * "Pay" "Salary"
  Assets:Cash:CAD  500 CAD
  Income:Work""")
    )
    assert (
        '<td class="bc-num bc-col-debit"></td>'
        '<td class="bc-col-flag" rowspan="1">*</td>' in html
    )
    assert '<td class="bc-num bc-col-credit">500</td>' in html


def test_debit_shows_absolute_value_when_title_has_currency():
    body = """2024-01-01 * "Mixed"
  Assets:Cash:CAD  -5 CAD
  Assets:Cash:USD  -5 USD
  Expenses:Food"""
    html = render_register(parse_block(body))
    assert '<span class="bc-title-currency">CAD</span>' in html
    assert '<td class="bc-num bc-col-debit">5</td>' in html


def test_each_posting_on_the_register_account_gets_its_own_row_and_amount():
    body = """2026-01-01 * "" "Sample trip"
  Assets:Vehicle:Odometer  -1,000 KM
  Assets:Vehicle:Odometer   1,012 KM
  Assets:Vehicle:Odometer      14 KM
  Equity:Odometer"""
    html = render_register(parse_block(body))
    assert html.count("<tr") == 4  # header row plus three transaction rows
    assert '<td class="bc-num bc-col-debit">1000</td>' in html
    assert '<td class="bc-num bc-col-credit">1012</td>' in html
    assert '<td class="bc-num bc-col-credit">14</td>' in html
    assert html.count(break_account("Equity:Odometer")) == 3


def test_single_counterpart_is_shown_on_every_row():
    body = """2026-01-01 * "" "Split"
  Assets:Cash:CAD  -10 CAD
  Assets:Cash:CAD  -5 CAD
  Expenses:Food"""
    html = render_register(parse_block(body))
    assert html.count(break_account("Expenses:Food")) == 2


def test_posting_notes_fill_the_memo_and_narration_moves_to_a_footer():
    body = """2026-01-01 * "" "Sample trip"
  Assets:Vehicle:Odometer  -1,000 KM  ; start reading
  Assets:Vehicle:Odometer   1,012 KM
  Assets:Vehicle:Odometer      14 KM  ; assumed return distance
  Equity:Odometer"""
    html = render_register(parse_block(body))
    assert '<td class="bc-col-memo">start reading</td>' in html
    assert '<td class="bc-col-memo">assumed return distance</td>' in html
    assert (
        '<tr class="bc-txn-footer"><td class="bc-col-memo" colspan="8">'
        "Sample trip</td></tr>"
    ) in html


def test_counterpart_notes_are_footer_lines_labelled_with_the_account():
    body = """2026-01-01 * "" "Sample trip"
  Assets:Vehicle:Odometer  -1,000 KM
  Assets:Vehicle:Odometer   1,012 KM
  Equity:Odometer                    ; balancing entry"""
    html = render_register(parse_block(body))
    assert (
        '<tr class="bc-txn-footer"><td class="bc-col-memo" colspan="8">'
        "Equity:Odometer: balancing entry</td></tr>"
    ) in html


def test_without_notes_the_narration_stays_in_the_memo_cell():
    body = """2024-01-02 * "Shop" "Books"
  Liabilities:Card  -20 USD
  Expenses:Books    20 USD"""
    html = render_register(parse_block(body))
    assert 'rowspan="1">Books</td>' in html
    assert "bc-txn-footer" not in html


def test_break_account_adds_zero_width_space_after_each_colon():
    assert break_account("Expenses:Travel:Food") == "Expenses:\u200bTravel:\u200bFood"


def test_text_is_escaped():
    body = """2024-01-01 * "<script>" "x & y"
  Assets:Cash:CAD  -1 CAD
  Expenses:Food"""
    html = render_register(parse_block(body))
    assert "&lt;script&gt;" in html
    assert "x &amp; y" in html
    assert "<script>" not in html


def test_unparsed_entries_are_listed():
    html = render_register(parse_block("2024-01-01 open Assets:Cash:CAD CAD"))
    assert '<div class="bc-error">' in html
    assert "line 1: 2024-01-01 open Assets:Cash:CAD CAD" in html
