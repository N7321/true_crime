SELECT i.id, i.category, i.name
FROM forensic.indicators AS i
WHERE NOT EXISTS (SELECT 1 FROM forensic.episode_indicators AS ei WHERE ei.indicator_id = i.id)
ORDER BY i.category, i.name, i.id
LIMIT :limit OFFSET :offset
