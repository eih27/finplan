# Simulated assumptions

The dataset has sales only. Everything here was **chosen by us** to resemble a plausible gift wholesaler. The values live in
`config/assumptions.yaml` and in blue cells in the Excel model.

| Area | Assumption | Why it matters |
|---|---|---|
| Unit cost | 36-46% of list price by category; +4% in FY2011 (budget said +3%) | Sets every gross margin |
| List price | Median price charged in the product's first year | Real discounts then create real margin differences |
| Returned stock | 60% goes back on the shelf at cost | Lowers COGS slightly |
| Payroll | 53 people at the start of FY2011, five departments, 18% benefits | The largest fixed cost |
| Fulfillment | $28.50 per order and $0.062 per unit in FY2011 | Falls with volume |
| Marketing | 4.0% of net revenue (budget 3.7%) | |
| Working capital | 25 days receivables, 75 days inventory, 30 days payables | Drives the summer cash dip |
| Financing | $1.0M loan at 6%, 27% tax, 30% dividend payout | |
| Opening balance | $900K cash, November 30, 2009 | Opening retained earnings are derived once, on that date |

**Actual FY2011 costs are simulated too.** They were set to differ from budget on purpose, so cost *rate* variances demonstrate the method and
are not findings. Volume, average price, mix, returns, shipping, marketplace fees and bad debt variances rest on observed data.

## Simplifications
- Loss years earn no tax credit and losses do not carry forward.
- Bad debt is a normal expense; it does not adjust receivables separately.
- There is no credit line. If cash goes below zero the model shows it instead of borrowing.
