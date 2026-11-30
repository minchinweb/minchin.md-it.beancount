minchin.md-it.beancount
========================

A Markdown-It-Py plugin that draws ``beancount`` (or ``bean``) fenced blocks as
checkbook-style registers. It is the Pelican-side counterpart of the Obsidian
plugin `beancount-register <https://github.com/MinchinWeb/obsidian-beancount-register>`_,
and it renders the same layout and class names.

.. code-block:: markdown

   ```beancount
   2024-09-26 * "Airbnb Payments" "Paris Trip" #ParisTrip
     Liabilities:CreditCard:MyBank                    -200 EUR
     Expenses:Travel:Accomodation
   ```

Use with Pelican
----------------

Add the plugin to the CommonMark reader's extensions in ``pelicanconf.py``:

.. code-block:: python

   import minchin.md_it.beancount

   COMMONMARK["extensions"].append(minchin.md_it.beancount.beancount_plugin)

Add the stylesheet rules from ``sample/beancount-register.css`` to your theme.
For Seafoam, that means a LESS file in ``css_src/less/`` imported from
``bootstrap.seafoam.less``.

How it works
------------

- Each entry is parsed with the official ``beancount`` package. Missing amounts
  are filled in by Beancount's own booking step, so one posting with no amount
  is the negative of the others.
- A register is drawn for each account the transactions share. Ties go to
  Assets or Liabilities. The title bar shows the account and, when the amounts
  share one, the currency.
- Negative amounts are shown as Debit and positive amounts as Credit. This is
  the bank-statement convention, not the double-entry asset one.
- Entries that do not parse are listed under "Not shown in the register", and
  the rest of the block still renders.

Limits
------

- The Balance column is present but empty.
- Beancount directives other than transactions (``open``, ``balance``, ...) are
  not drawn.
- The optional Pygments lexer for Beancount (``pygments-beancount``) is not
  used: register blocks are replaced before highlighting, so it only matters
  for other code blocks.

Licence
-------

MIT. See ``LICENSE.txt``.
