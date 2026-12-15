SET LOCAL search_path = forensic, pg_catalog;

ALTER TABLE examinations ADD CONSTRAINT examination_id_status_unique UNIQUE (id, status);

CREATE TABLE examination_conclusions (
    examination_id bigint PRIMARY KEY,
    examination_status text GENERATED ALWAYS AS ('completed'::text) STORED NOT NULL,
    summary text NOT NULL CHECK (btrim(summary) <> ''),
    CONSTRAINT conclusion_requires_completed_examination
        FOREIGN KEY (examination_id, examination_status) REFERENCES examinations (id, status)
        ON DELETE RESTRICT ON UPDATE RESTRICT
);
GRANT SELECT (examination_id, summary) ON examination_conclusions TO forensic_app;

INSERT INTO examination_conclusions (examination_id, summary)
SELECT id, conclusion FROM examinations WHERE status = 'completed';

ALTER TABLE examinations DROP COLUMN conclusion;

CREATE FUNCTION verify_completed_examination() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, forensic AS $$
DECLARE
    checked_id bigint;
BEGIN
    IF TG_TABLE_NAME = 'examinations' THEN
        checked_id := NEW.id;
    ELSE
        checked_id := OLD.examination_id;
    END IF;

    IF EXISTS (
        SELECT 1 FROM forensic.examinations
        WHERE id = checked_id AND status = 'completed'
    ) AND NOT EXISTS (
        SELECT 1 FROM forensic.examination_conclusions
        WHERE examination_id = checked_id
    ) THEN
        RAISE EXCEPTION USING ERRCODE = '23514',
            MESSAGE = 'Completed examination requires a conclusion';
    END IF;
    RETURN NULL;
END;
$$;

CREATE CONSTRAINT TRIGGER completed_examination_has_conclusion
    AFTER INSERT OR UPDATE ON examinations
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION verify_completed_examination();

CREATE FUNCTION protect_conclusion() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, forensic AS $$
BEGIN
    RAISE EXCEPTION USING ERRCODE = '23514', MESSAGE = 'Examination conclusion is immutable';
END;
$$;

CREATE TRIGGER protect_examination_conclusion
    BEFORE UPDATE OR DELETE ON examination_conclusions
    FOR EACH ROW EXECUTE FUNCTION protect_conclusion();
