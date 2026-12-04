# Invoice totals fail without an explicit tax rate

Invoices and order totals now fail when the tax rate is omitted. mypy reports an
incompatible default in `src/billing.py`, and several invoice tests fail at
runtime. The default tax rate should be twenty percent; an explicit rate must
still be honored.
