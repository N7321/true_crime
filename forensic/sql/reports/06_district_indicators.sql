SELECT ep.district, i.id AS indicator_id, i.name, i.category, count(*) AS episode_count
FROM forensic.v_episode_context ep
JOIN forensic.episode_indicators ei ON ei.episode_id = ep.episode_id
JOIN forensic.indicators i ON i.id = ei.indicator_id
WHERE ep.occurred_at >= :occurred_from AND ep.occurred_at < :occurred_to
  AND (CAST(:district AS text) IS NULL OR ep.district = :district)
GROUP BY ep.district, i.id
HAVING count(*) >= :min_episodes
ORDER BY episode_count DESC, ep.district, i.id
LIMIT :limit OFFSET :offset
