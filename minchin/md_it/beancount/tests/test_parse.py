# Copyright (c) 2026 William Minchin
from __future__ import annotations

from minchin.md_it.beancount.parse import parse_block

PARIS = """2024-09-26 * "Airbnb Payments" "Paris Trip" #ParisTrip
  Liabilities:CreditCard:MyBank                    -200 EUR
  Expenses:Travel:Accomodation

2024-09-26 * "Corner Cafe" "Breakfast"
  Assets:PocketCash:EUR                    -0.70 EUR
  Expenses:Travel:Food"""


def test_parses_two_transactions():
    parsed = parse_block(PARIS)
    assert [t.narration for t in parsed.transactions] == ["Paris Trip", "Breakfast"]
    assert parsed.transactions[0].payee == "Airbnb Payments"
    assert parsed.transactions[0].flag == "*"
    assert parsed.transactions[0].date == "2024-09-26"
    assert parsed.unparsed == []


def test_keeps_written_amount_text():
    first = parse_block(PARIS).transactions[0]
    assert (
        first.postings[0].account,
        first.postings[0].units,
        first.postings[0].currency,
    ) == (
        "Liabilities:CreditCard:MyBank",
        "-200",
        "EUR",
    )


def test_infers_missing_amount_as_beancount_does():
    first = parse_block(PARIS).transactions[0]
    assert (first.postings[1].units, first.postings[1].currency) == ("200", "EUR")


def test_leaves_amount_null_when_it_cannot_be_inferred():
    body = """2024-01-01 * "A" "B"
  Expenses:One
  Expenses:Two"""
    postings = parse_block(body).transactions[0].postings
    assert [p.units for p in postings] == [None, None]


def test_reports_non_transaction_directives():
    parsed = parse_block("2024-01-01 open Assets:Cash:CAD CAD")
    assert parsed.transactions == []
    assert [u.text for u in parsed.unparsed] == ["2024-01-01 open Assets:Cash:CAD CAD"]


def test_one_broken_entry_does_not_hide_the_others():
    body = """2024-01-01 * "Broken"
  Expenses:Food  10 CAD CAD CAD

2024-01-02 * "Fine" "Works"
  Assets:Cash:CAD  -5 CAD
  Expenses:Food"""
    parsed = parse_block(body)
    assert [t.narration for t in parsed.transactions] == ["Works"]
    assert [u.line for u in parsed.unparsed] == [0]


def test_comment_and_blank_lines_are_ignored():
    body = """; a comment
2024-01-01 * "Shop" "Milk"
  ; inline comment
  Assets:Cash:CAD  -5 CAD
  Expenses:Food"""
    parsed = parse_block(body)
    assert [t.narration for t in parsed.transactions] == ["Milk"]
    assert parsed.unparsed == []
