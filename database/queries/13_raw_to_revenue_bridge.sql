-- Business question: How do we get from the published file to net revenue? Every row is accounted for.
-- Techniques: UNION ALL, CASE, join to the rules table
SELECT k.is_included, k.in_net_revenue, k.record_class, k.pnl_line, COUNT(*) AS row_count,
       ROUND(SUM(x.amount_usd), 2) AS amount_usd, k.reason
FROM (SELECT record_class, amount_usd FROM fact_transactions
      UNION ALL SELECT record_class, amount_usd FROM transaction_exclusions) x
JOIN dim_record_class k USING (record_class)
GROUP BY k.is_included, k.in_net_revenue, k.record_class, k.pnl_line, k.reason
ORDER BY k.in_net_revenue DESC, k.is_included DESC, row_count DESC;
