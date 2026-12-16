WITH cohorts AS (
    SELECT date_trunc('month', opened_at AT TIME ZONE 'UTC')::date AS month,
           status, result, extract(epoch FROM closed_at - opened_at) / 3600 AS hours_to_close
    FROM forensic.link_reviews
    WHERE opened_at >= :opened_from AND opened_at < :opened_to
), aggregates AS (
    SELECT month, count(*) AS started, count(*) FILTER (WHERE status='pending') AS pending,
           count(*) FILTER (WHERE status='closed') AS closed,
           count(*) FILTER (WHERE result='confirmed') AS confirmed,
           count(*) FILTER (WHERE result='rejected') AS rejected,
           count(*) FILTER (WHERE result='inconclusive') AS inconclusive,
           round(avg(hours_to_close), 2) AS mean_hours_to_close
    FROM cohorts
    GROUP BY month
)
SELECT *, round(confirmed * 100.0 / nullif(closed, 0), 2) AS confirmed_percent,
       CAST(sum(closed) OVER (ORDER BY month) AS bigint) AS cumulative_closed
FROM aggregates
ORDER BY month
LIMIT :limit OFFSET :offset
