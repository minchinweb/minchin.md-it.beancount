=========
Changelog
=========

- :release:`1.0.1 <2026-11-30>`
- :bug:`-` Draw every posting on the register account with its own row and
  amount. Before, only the first was drawn.
- :bug:`-` Show each posting's ``;`` comment as its note in the Memo column.
  When a transaction has notes, its narration moves to a footer row under its
  rows, and notes on other accounts are listed there, labelled with the account.
- :release:`1.0.0 <2026-11-30>`
- :feature:`-` Parse ``beancount`` and ``bean`` fenced blocks with the official
  ``beancount`` package, filling in missing amounts with Beancount's booking.
- :feature:`-` Draw a checkbook-style register for each account the
  transactions share, with Debit and Credit columns and the account and
  currency in the title bar.
