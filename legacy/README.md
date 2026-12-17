# Where this project started

`main.py` and `products.csv` are the original first script of this repository: a 6-product
stock snapshot, written while learning pandas. They are kept unchanged on purpose.

The same logic now lives in `src/olist/stock_snapshot.py` with tests in
`tests/test_stock_snapshot.py`, which use this original dirty CSV (a duplicate row, a
`29.99 USD` price, a missing price and an untidy category) as the test fixture.
