SELECT account_id, strftime('%Y-%m', booked_at) AS month, COUNT(*) AS transaction_count
FROM transactions
GROUP BY account_id, month;

SELECT account_id, strftime('%Y-%m', booked_at) AS month, SUM(amount) AS total_amount
FROM transactions
GROUP BY account_id, month;