# charge-list-prices

Operator list prices for [Charge](https://charge.gundelach.pw), in the format described in
`docs/list-prices.md` in the charge repository.

`list-prices.json` is updated a few times a day by an automated job that reads the
operators' own public price pages (OK, Circle K, Q8, Eviny, E.ON). Prices are ad hoc
(no subscription, no membership), kr/kWh including VAT. Only prices whose VAT status
is known are included.

Raw file: https://raw.githubusercontent.com/lucas-gundehug/charge-list-prices/main/list-prices.json
