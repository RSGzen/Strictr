# Express shipping crashes

Standard shipping orders work, but an express order raises a name error inside
`src/shipping.py`. Ruff reports an undefined name. Express orders should add the
per-kilogram surcharge defined in `src/rates.py`.
