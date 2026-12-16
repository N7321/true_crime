SELECT r.id, r.opened_at, r.episode_low_id, r.episode_high_id, r.rationale,
       a.case_id AS first_case_id, b.case_id AS second_case_id,
       (SELECT count(*) FROM forensic.episode_indicators x
        JOIN forensic.episode_indicators y USING (indicator_id)
        WHERE x.episode_id = a.id AND y.episode_id = b.id) AS shared_count
FROM forensic.link_reviews r
JOIN forensic.episodes a ON a.id = r.episode_low_id
JOIN forensic.episodes b ON b.id = r.episode_high_id
WHERE r.status = 'pending' AND r.opened_at <= :opened_before
ORDER BY r.opened_at, r.id
LIMIT :limit OFFSET :offset
