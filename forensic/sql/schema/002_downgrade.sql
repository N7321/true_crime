SET LOCAL search_path = forensic, pg_catalog;
DROP TRIGGER completed_examination_has_conclusion ON examinations;
DROP FUNCTION verify_completed_examination();
ALTER TABLE examinations ADD COLUMN conclusion text;
UPDATE examinations AS exam SET conclusion = c.summary
FROM examination_conclusions AS c WHERE c.examination_id = exam.id;
DROP TABLE examination_conclusions;
DROP FUNCTION protect_conclusion();
ALTER TABLE examinations DROP CONSTRAINT examination_id_status_unique;
ALTER TABLE examinations ADD CONSTRAINT inline_conclusion CHECK (
    (status = 'completed') = (conclusion IS NOT NULL)
    AND (conclusion IS NULL OR btrim(conclusion) <> '')
);
