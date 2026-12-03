# Catalog totals are a cent low

The catalog verification is failing. Ruff reports an unused import in
`src/catalog.py`, and some taxed totals are one cent lower than the price list
expects. Standard catalog tests pass because they use whole-currency prices.
