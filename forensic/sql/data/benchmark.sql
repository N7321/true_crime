SET LOCAL search_path = forensic, pg_catalog;

CREATE TABLE IF NOT EXISTS benchmark_dataset (episodes integer PRIMARY KEY);

DO $$
DECLARE
    scale integer := current_setting('forensic.benchmark_episodes')::integer;
BEGIN
    IF EXISTS (SELECT 1 FROM benchmark_dataset WHERE episodes = scale) THEN
        RETURN;
    END IF;
    IF EXISTS (SELECT 1 FROM cases UNION ALL SELECT 1 FROM scenes UNION ALL SELECT 1 FROM indicators) THEN
        RAISE EXCEPTION 'Use a fresh benchmark database for a different scale';
    END IF;

    INSERT INTO cases (id, case_number, registered_on, status)
    SELECT n, 'BENCH-' || n, date '2018-01-01' + n % 2700, 'open'
    FROM generate_series(1, (scale + 119) / 120) n;

    INSERT INTO scenes (id, address, district, place_type)
    SELECT n, 'Синтетический адрес ' || n, 'Учебный район ' || (1 + n % 24), 'улица'
    FROM generate_series(1, 960) n;

    INSERT INTO indicators (id, name, category, description)
    SELECT n, 'Признак ' || n, 'след', 'Признак для замеров'
    FROM generate_series(1, 2000) n;

    INSERT INTO episodes (id, case_id, scene_id, occurred_at, category, description)
    SELECT n, 1 + (n-1) / 120, 1 + (n::bigint * 797 + n / 61) % 960,
           timestamptz '2018-01-01 09:00:00+00' + ((n::bigint * 1013 + n / 47) % 2800) * interval '1 day',
           (ARRAY['кража','мошенничество','повреждение имущества'])[1 + n % 3],
           'Синтетический эпизод для замеров ' || n
    FROM generate_series(1, scale) n;

    INSERT INTO episode_indicators (episode_id, indicator_id, rationale)
    SELECT n, 1 + (n::bigint * 227 + n / 63 + position * 397) % 2000, 'Синтетическая отметка'
    FROM generate_series(1, scale) n CROSS JOIN generate_series(0, 3) position;

    INSERT INTO evidence (id, episode_id, inventory_number, kind, collected_on, description)
    SELECT id, id, 'BENCH-E-' || id, 'образец', (occurred_at AT TIME ZONE 'UTC')::date,
           'Синтетическое доказательство ' || id
    FROM episodes WHERE id % 2 = 0;

    INSERT INTO examinations (id, evidence_id, kind, requested_on, due_on, status, finished_on)
    SELECT id, id,
           CASE WHEN (id / 2) % 9 = 0 THEN 'визуальная' ELSE 'сравнительная' END,
           collected_on + 1, collected_on + 12,
           CASE WHEN (id / 2) % 7 = 0 THEN 'pending' ELSE 'completed' END,
           CASE WHEN (id / 2) % 7 <> 0 THEN collected_on + 8 END
    FROM evidence;

    INSERT INTO examination_conclusions (examination_id, summary)
    SELECT id, 'Синтетическое заключение ' || id FROM examinations WHERE status = 'completed';

    INSERT INTO benchmark_dataset VALUES (scale);
END;
$$;
