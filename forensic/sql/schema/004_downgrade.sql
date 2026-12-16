DROP FUNCTION forensic.refresh_monthly_episode_counts();
DROP MATERIALIZED VIEW forensic.mv_monthly_episode_counts;
DROP VIEW forensic.v_examination_register;
DROP VIEW forensic.v_episode_context;

DROP INDEX forensic.ix_pending_examinations_kind_due;
DROP INDEX forensic.ix_episode_indicators_lookup;
DROP INDEX forensic.ix_episodes_occurred_at;
