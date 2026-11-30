SELECT i.state_code, COUNT(*) AS institutions,
       ROUND(AVG(i.median_earnings_10yr), 0) AS avg_of_institution_medians
FROM institution i
WHERE i.ownership_id = 1 AND i.median_earnings_10yr IS NOT NULL
GROUP BY i.state_code
HAVING COUNT(*) >= 10
ORDER BY avg_of_institution_medians DESC
LIMIT 15
