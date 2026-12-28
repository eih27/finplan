# How each kind of row is handled

All 1,067,371 raw rows are kept and classified. 1,024,506 count toward the financials; 42,865 are in
`transaction_exclusions` with a reason. Query `13_raw_to_revenue_bridge.sql` reproduces this table.

| What we found | Rows | USD | Treatment |
|---|---:|---:|---|
| Ordinary sales | 1,002,145 | 30,398,020 | Gross merchandise sales |
| Later or partial cancellations (invoice starts with C) | 16,704 | -595,857 | Returns, subtracted from revenue |
| Shipping charged to customers | 3,771 | 683,835 | Shipping income |
| Manual adjustments | 1,454 | -58,024 | Net revenue, own line |
| Discounts | 173 | -20,321 | Subtracted from revenue |
| Amazon fees, bank charges, commission, samples, bad debt | 259 | -660,375 | Real operating costs, not negative sales |
| Same rows in both yearly sheets | 22,523 | 595,601 | Excluded: would double-count Dec 1-9, 2010 |
| Identical line repeated in one sheet | 11,812 | 85,562 | Excluded: judgment call, see below |
| Zero price | 6,014 | 0 | Excluded: stock write-offs and notes |
| Orders cancelled in full the same day | 2,424 | 0 | Both sides excluded: entry errors |
| Gift vouchers | 78 | 2,661 | Excluded: a liability until redeemed |
| Test products | 14 | 321 | Excluded |

These totals include the nine days of December 2011. Annual figures do not.

## Judgment calls worth challenging
- **Repeated lines.** Some may be real repeat scans. Keeping them would raise gross sales by 0.28%.
- **Same-day cancellations.** Two of them are huge: 80,995 and 74,215 units, cancelled within 16 minutes. Counting them would
  add $388K to both sales and returns without changing net revenue.
- **Invoice 556444.** 60 baskets were keyed at 649.50 GBP each and reversed minutes later as a manual credit. The rule above cannot
  match that pair, so it is listed by hand in `config/data_rules.yaml`.
- **Missing customer numbers.** Those sales stay in revenue under customer 0 and are left out of customer analysis.
- **Missing descriptions.** The product takes its most common description from other rows.
- **Categories are ours.** They come from words in the description, so some products will be misfiled.
