CREATE INDEX ix_pending_examinations_kind_due ON forensic.examinations (kind, due_on, id)
    INCLUDE (evidence_id) WHERE status = 'pending';
CREATE INDEX ix_episode_indicators_lookup ON forensic.episode_indicators (indicator_id, episode_id);
CREATE INDEX ix_episodes_occurred_at ON forensic.episodes (occurred_at) INCLUDE (scene_id, case_id);
