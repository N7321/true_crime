SELECT c.id, c.case_number, c.status, c.registered_on,
       (SELECT count(*) FROM forensic.episodes ep WHERE ep.case_id = c.id) AS episode_count,
       (SELECT max(ep.occurred_at) FROM forensic.episodes ep WHERE ep.case_id = c.id) AS last_episode_at
FROM forensic.cases c
WHERE c.registered_on >= :registered_from
ORDER BY c.registered_on DESC, c.id DESC
LIMIT :limit OFFSET :offset
