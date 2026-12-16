WITH districts AS (
    SELECT DISTINCT district FROM forensic.scenes
    WHERE CAST(:district AS text) IS NULL OR district = :district
), months AS (
    SELECT series::date AS month
    FROM generate_series(CAST(:from_month AS timestamp), CAST(:until_month AS timestamp) - interval '1 month',
                         interval '1 month') AS series
), activity AS (
    SELECT date_trunc('month', e.occurred_at AT TIME ZONE 'UTC')::date AS month,
           s.district, count(*) AS episode_count, count(DISTINCT e.case_id) AS case_count
    FROM forensic.episodes e
    JOIN forensic.scenes s ON s.id = e.scene_id
    WHERE e.occurred_at >= (CAST(:from_month AS timestamp) AT TIME ZONE 'UTC')
      AND e.occurred_at < (CAST(:until_month AS timestamp) AT TIME ZONE 'UTC')
      AND (CAST(:district AS text) IS NULL OR s.district = :district)
    GROUP BY 1, 2
), filled AS (
    SELECT m.month, d.district, coalesce(a.episode_count, 0) AS episode_count,
           coalesce(a.case_count, 0) AS case_count
    FROM months m CROSS JOIN districts d
    LEFT JOIN activity a ON a.month = m.month AND a.district = d.district
)
SELECT month, district, episode_count, case_count,
       episode_count - lag(episode_count) OVER (PARTITION BY district ORDER BY month) AS month_delta,
       CAST(sum(episode_count) OVER (PARTITION BY district ORDER BY month) AS bigint) AS cumulative_episodes
FROM filled
ORDER BY month, district
LIMIT :limit OFFSET :offset
