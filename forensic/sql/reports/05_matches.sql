WITH source_indicators AS (
    SELECT indicator_id FROM forensic.episode_indicators WHERE episode_id = :episode
), scored AS (
    SELECT ep.episode_id, ep.case_id, ep.occurred_at, ep.category, ep.district,
           count(*) AS shared_count,
           jsonb_agg(jsonb_build_object('id', i.id, 'name', i.name, 'category', i.category)
                     ORDER BY i.id) AS shared_indicators
    FROM source_indicators AS source
    JOIN forensic.episode_indicators AS candidate USING (indicator_id)
    JOIN forensic.indicators AS i ON i.id = candidate.indicator_id
    JOIN forensic.v_episode_context AS ep ON ep.episode_id = candidate.episode_id
    WHERE ep.episode_id <> :episode
      AND (CAST(:district AS text) IS NULL OR ep.district = :district)
      AND (CAST(:category AS text) IS NULL OR ep.category = :category)
      AND (CAST(:occurred_from AS timestamptz) IS NULL OR ep.occurred_at >= :occurred_from)
      AND (CAST(:occurred_to AS timestamptz) IS NULL OR ep.occurred_at < :occurred_to)
    GROUP BY ep.episode_id, ep.case_id, ep.occurred_at, ep.category, ep.district
    HAVING count(*) >= :min_shared
)
SELECT s.*, rank() OVER (ORDER BY s.shared_count DESC) AS rank,
       r.id AS review_id, r.status AS review_status
FROM scored AS s
LEFT JOIN forensic.link_reviews AS r
       ON r.episode_low_id = least(:episode, s.episode_id)
      AND r.episode_high_id = greatest(:episode, s.episode_id)
ORDER BY shared_count DESC, occurred_at DESC, episode_id
LIMIT :limit OFFSET :offset
