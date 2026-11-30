SELECT f.cip4, f.title, COUNT(*) AS reporting_programs,
       ROUND(AVG(p.median_earnings_1yr), 0) AS avg_of_program_earnings_medians,
       ROUND(AVG(p.median_debt), 0) AS avg_of_program_debt_medians
FROM program p
JOIN field f ON f.cip4 = p.cip4
WHERE p.cred_level = 3
  AND p.median_earnings_1yr IS NOT NULL
  AND p.median_debt IS NOT NULL
GROUP BY f.cip4, f.title
HAVING COUNT(*) >= 10
ORDER BY avg_of_program_earnings_medians DESC
LIMIT 25
