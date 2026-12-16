SELECT x.id, x.evidence_id, e.inventory_number, x.kind, x.due_on,
       c.case_number, e.episode_id, CAST(:as_of AS date) - x.due_on AS overdue_days
FROM forensic.examinations AS x
JOIN forensic.evidence AS e ON e.id = x.evidence_id
JOIN forensic.episodes AS ep ON ep.id = e.episode_id
JOIN forensic.cases AS c ON c.id = ep.case_id
WHERE x.status = 'pending' AND x.kind = :kind AND x.due_on < :as_of
ORDER BY x.due_on, x.id
LIMIT :limit OFFSET :offset
