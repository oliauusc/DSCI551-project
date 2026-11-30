SELECT i.name, i.state_code, o.label AS ownership, f.title,
       p.graduates, p.median_earnings_1yr, p.median_debt,
       ROUND(p.median_earnings_1yr / NULLIF(p.median_debt, 0), 3) AS earnings_debt_ratio
FROM program p
JOIN institution i ON i.unitid = p.unitid
JOIN ownership o ON o.ownership_id = i.ownership_id
JOIN field f ON f.cip4 = p.cip4
WHERE p.cip4 = :cip4 AND p.cred_level = 3
  AND p.median_earnings_1yr IS NOT NULL
  AND p.median_debt > 0
  AND p.graduates >= :minimum_graduates
ORDER BY earnings_debt_ratio DESC
LIMIT 20
