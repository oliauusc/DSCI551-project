SELECT y.academic_year, o.label AS ownership, COUNT(*) AS institutions,
       ROUND(AVG(y.tuition_in_state), 0) AS avg_in_state_tuition
FROM institution_year y
JOIN institution i ON i.unitid = y.unitid
JOIN ownership o ON o.ownership_id = i.ownership_id
WHERE y.tuition_in_state IS NOT NULL
GROUP BY y.academic_year, o.label
ORDER BY y.academic_year, o.label
