SELECT i.state_code, o.label AS ownership, COUNT(*) AS institutions,
       ROUND(AVG(y.net_price), 0) AS avg_net_price,
       ROUND(AVG(i.grad_debt_median), 0) AS avg_of_institution_debt_medians
FROM institution i
JOIN ownership o ON o.ownership_id = i.ownership_id
JOIN institution_year y ON y.unitid = i.unitid AND y.academic_year = :year
WHERE y.net_price IS NOT NULL OR i.grad_debt_median IS NOT NULL
GROUP BY i.state_code, o.label
HAVING COUNT(*) >= 5
ORDER BY i.state_code, o.label
