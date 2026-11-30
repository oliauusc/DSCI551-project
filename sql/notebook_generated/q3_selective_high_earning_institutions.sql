SELECT i.unitid, i.name, i.state_code, o.label AS ownership,
       y.admission_rate, i.median_earnings_10yr
FROM institution_year y
JOIN institution i ON i.unitid = y.unitid
JOIN ownership o ON o.ownership_id = i.ownership_id
WHERE y.academic_year = :year
  AND y.admission_rate < :admission_threshold
  AND i.median_earnings_10yr > :earnings_threshold
ORDER BY i.median_earnings_10yr DESC
