SET LOCAL search_path = forensic, pg_catalog;

CREATE VIEW v_episode_context AS
SELECT ep.id AS episode_id, ep.case_id, ep.scene_id, ep.occurred_at, ep.category, c.case_number, s.district
FROM episodes ep
JOIN cases c ON c.id = ep.case_id
JOIN scenes s ON s.id = ep.scene_id;

CREATE VIEW v_examination_register AS
SELECT x.id AS examination_id, x.evidence_id, x.kind, x.requested_on, x.due_on, x.status,
       x.finished_on, c.summary AS conclusion, e.inventory_number, ep.id AS episode_id, ep.case_id
FROM examinations x
JOIN evidence e ON e.id = x.evidence_id
JOIN episodes ep ON ep.id = e.episode_id
LEFT JOIN examination_conclusions c ON c.examination_id = x.id;

CREATE MATERIALIZED VIEW mv_monthly_episode_counts AS
SELECT date_trunc('month', occurred_at AT TIME ZONE 'UTC')::date AS month, district, category,
       count(*) AS episode_count
FROM v_episode_context
GROUP BY 1, 2, 3;

CREATE UNIQUE INDEX mv_monthly_episode_counts_key ON mv_monthly_episode_counts (month, district, category);

CREATE FUNCTION refresh_monthly_episode_counts() RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, forensic AS $$
BEGIN
    IF NOT pg_try_advisory_xact_lock(47031303) THEN
        RAISE EXCEPTION USING ERRCODE = '55P03', MESSAGE = 'A summary refresh is already running';
    END IF;
    REFRESH MATERIALIZED VIEW CONCURRENTLY forensic.mv_monthly_episode_counts;
END;
$$;

REVOKE ALL ON FUNCTION refresh_monthly_episode_counts() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION refresh_monthly_episode_counts() TO forensic_app;
GRANT SELECT ON v_episode_context, v_examination_register, mv_monthly_episode_counts TO forensic_app;
