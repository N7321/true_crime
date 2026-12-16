SET LOCAL search_path = forensic, pg_catalog;

CREATE FUNCTION register_episode(
    p_case bigint, p_scene bigint, p_occurred timestamptz, p_category text,
    p_description text, p_indicators jsonb
) RETURNS bigint LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, forensic AS $$
DECLARE
    new_id bigint;
BEGIN
    INSERT INTO forensic.episodes (case_id, scene_id, occurred_at, category, description)
    VALUES (p_case, p_scene, p_occurred, p_category, p_description)
    RETURNING id INTO new_id;

    INSERT INTO forensic.episode_indicators (episode_id, indicator_id, rationale)
    SELECT new_id, x.indicator_id, x.rationale
    FROM jsonb_to_recordset(p_indicators) AS x(indicator_id bigint, rationale text);
    RETURN new_id;
END;
$$;

CREATE FUNCTION register_evidence_and_examination(
    p_episode bigint, p_inventory text, p_evidence_kind text, p_collected date,
    p_description text, p_exam_kind text, p_requested date, p_due date
) RETURNS TABLE (evidence_id bigint, examination_id bigint)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, forensic AS $$
BEGIN
    IF p_requested < p_collected THEN
        RAISE EXCEPTION USING ERRCODE = '23514',
            MESSAGE = 'Examination cannot be requested before evidence collection';
    END IF;

    INSERT INTO forensic.evidence (episode_id, inventory_number, kind, collected_on, description)
    VALUES (p_episode, p_inventory, p_evidence_kind, p_collected, p_description)
    RETURNING id INTO evidence_id;

    INSERT INTO forensic.examinations (evidence_id, kind, requested_on, due_on)
    VALUES (register_evidence_and_examination.evidence_id, p_exam_kind, p_requested, p_due)
    RETURNING id INTO examination_id;
    RETURN NEXT;
END;
$$;

CREATE FUNCTION finish_examination(p_id bigint, p_date date, p_summary text)
RETURNS bigint LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, forensic AS $$
DECLARE
    current_status text;
BEGIN
    SELECT status INTO current_status FROM forensic.examinations WHERE id = p_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION USING ERRCODE = 'P0002', MESSAGE = 'Examination not found';
    END IF;
    IF current_status <> 'pending' THEN
        RAISE EXCEPTION USING ERRCODE = 'P2001', MESSAGE = 'Examination already processed';
    END IF;

    UPDATE forensic.examinations SET status = 'completed', finished_on = p_date WHERE id = p_id;
    INSERT INTO forensic.examination_conclusions (examination_id, summary) VALUES (p_id, p_summary);
    RETURN p_id;
END;
$$;

CREATE FUNCTION cancel_examination(p_id bigint, p_date date)
RETURNS bigint LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, forensic AS $$
BEGIN
    UPDATE forensic.examinations
    SET status = 'cancelled', finished_on = p_date
    WHERE id = p_id AND status = 'pending';
    IF FOUND THEN
        RETURN p_id;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM forensic.examinations WHERE id = p_id) THEN
        RAISE EXCEPTION USING ERRCODE = 'P0002', MESSAGE = 'Examination not found';
    END IF;
    RAISE EXCEPTION USING ERRCODE = 'P2001', MESSAGE = 'Examination already processed';
END;
$$;

CREATE FUNCTION start_review(p_first bigint, p_second bigint, p_rationale text)
RETURNS bigint LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, forensic AS $$
DECLARE
    new_id bigint;
BEGIN
    INSERT INTO forensic.link_reviews (episode_low_id, episode_high_id, rationale)
    VALUES (least(p_first, p_second), greatest(p_first, p_second), p_rationale)
    RETURNING id INTO new_id;
    RETURN new_id;
END;
$$;

CREATE FUNCTION finish_review(p_id bigint, p_result text, p_comment text)
RETURNS bigint LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, forensic AS $$
DECLARE
    current_status text;
BEGIN
    SELECT status INTO current_status FROM forensic.link_reviews WHERE id = p_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION USING ERRCODE = 'P0002', MESSAGE = 'Link review not found';
    END IF;
    IF current_status <> 'pending' THEN
        RAISE EXCEPTION USING ERRCODE = 'P2002', MESSAGE = 'Link review already closed';
    END IF;

    UPDATE forensic.link_reviews
    SET status = 'closed', closed_at = greatest(clock_timestamp(), opened_at),
        result = p_result, comment = p_comment
    WHERE id = p_id;
    RETURN p_id;
END;
$$;

REVOKE ALL ON FUNCTION
    register_episode(bigint, bigint, timestamptz, text, text, jsonb),
    register_evidence_and_examination(bigint, text, text, date, text, text, date, date),
    finish_examination(bigint, date, text), cancel_examination(bigint, date),
    start_review(bigint, bigint, text), finish_review(bigint, text, text)
FROM PUBLIC;

GRANT EXECUTE ON FUNCTION
    register_episode(bigint, bigint, timestamptz, text, text, jsonb),
    register_evidence_and_examination(bigint, text, text, date, text, text, date, date),
    finish_examination(bigint, date, text), cancel_examination(bigint, date),
    start_review(bigint, bigint, text), finish_review(bigint, text, text)
TO forensic_app;

GRANT INSERT, UPDATE, DELETE ON cases, scenes, indicators TO forensic_app;
GRANT USAGE ON SEQUENCE cases_id_seq, scenes_id_seq, indicators_id_seq TO forensic_app;
GRANT UPDATE (category, description), DELETE ON episodes TO forensic_app;
GRANT UPDATE (description) ON evidence TO forensic_app;
