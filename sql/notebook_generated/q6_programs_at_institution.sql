SELECT i.name AS institution, f.cip4, f.title, c.label AS credential,
       p.graduates, p.median_debt, p.median_earnings_1yr
FROM program p
JOIN institution i ON i.unitid = p.unitid
JOIN field f ON f.cip4 = p.cip4
JOIN credential_level c ON c.cred_level = p.cred_level
WHERE p.unitid = :unitid AND p.median_earnings_1yr IS NOT NULL
ORDER BY p.median_earnings_1yr DESC
LIMIT 25
