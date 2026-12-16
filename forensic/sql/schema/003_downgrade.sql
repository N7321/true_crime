SET LOCAL search_path = forensic, pg_catalog;
REVOKE INSERT, UPDATE, DELETE ON cases, scenes, indicators FROM forensic_app;
REVOKE USAGE ON SEQUENCE cases_id_seq, scenes_id_seq, indicators_id_seq FROM forensic_app;
REVOKE UPDATE (category, description), DELETE ON episodes FROM forensic_app;
REVOKE UPDATE (description) ON evidence FROM forensic_app;

DROP FUNCTION register_episode(bigint, bigint, timestamptz, text, text, jsonb);
DROP FUNCTION register_evidence_and_examination(bigint, text, text, date, text, text, date, date);
DROP FUNCTION finish_examination(bigint, date, text), cancel_examination(bigint, date);
DROP FUNCTION start_review(bigint, bigint, text), finish_review(bigint, text, text);
