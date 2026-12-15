SET LOCAL search_path = forensic, pg_catalog;

CREATE TABLE IF NOT EXISTS seed_history (dataset text PRIMARY KEY);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM seed_history WHERE dataset = 'demo-v1') THEN
        RETURN;
    END IF;
    IF EXISTS (SELECT 1 FROM cases UNION ALL SELECT 1 FROM scenes UNION ALL SELECT 1 FROM indicators) THEN
        RAISE EXCEPTION 'The demo dataset requires an empty database';
    END IF;

    INSERT INTO cases (id, case_number, registered_on, status)
    SELECT n, 'DEMO-' || lpad(n::text, 3, '0'), date '2025-01-01' + n,
        (ARRAY['open','open','suspended','closed'])[1 + n % 4]
    FROM generate_series(1, 64) AS n;

    INSERT INTO scenes (id, address, district, place_type, latitude, longitude)
    SELECT n, 'Учебный адрес ' || n,
        (ARRAY['Северный','Центральный','Западный','Восточный'])[1 + n % 4],
        (ARRAY['улица','помещение','общественная зона'])[1 + n % 3],
        CASE WHEN n % 5 <> 0 THEN 55 + n / 1000.0 END,
        CASE WHEN n % 5 <> 0 THEN 37 + n / 1000.0 END
    FROM generate_series(1, 72) AS n;

    INSERT INTO indicators (id, name, category, description)
    SELECT n, (ARRAY['Повторяющийся символ','Схожая отметка','Тип носителя','Общий объект'])[1 + n % 4]
        || ' ' || n, (ARRAY['след','документ','обстановка'])[1 + n % 3],
        'Синтетический признак ' || n
    FROM generate_series(1, 90) AS n;

    INSERT INTO episodes (id, case_id, scene_id, occurred_at, category, description)
    SELECT n, 1 + (n - 1) % 64, 1 + (n - 1) % 72,
        timestamptz '2025-01-01 10:00:00+00' + ((n - 1) % 420) * interval '1 day',
        (ARRAY['кража','мошенничество','повреждение имущества'])[1 + (n - 1) % 3],
        'Вымышленный эпизод ' || n
    FROM generate_series(1, 540) AS n;

    INSERT INTO episode_indicators (episode_id, indicator_id, rationale)
    SELECT n, 1 + (n + position * 13) % 84, 'Зафиксировано в учебной карточке'
    FROM generate_series(1, 500) AS n CROSS JOIN generate_series(0, 2) AS position;
    INSERT INTO episode_indicators VALUES (1, 90, 'Дополнительная отметка только в одном эпизоде');

    INSERT INTO evidence (id, episode_id, inventory_number, kind, collected_on, description)
    SELECT n, n, 'DEMO-E-' || n,
        (ARRAY['образец','фотоматериал','документ'])[1 + n % 3],
        date '2025-01-01' + ((n - 1) % 420), 'Вымышленное доказательство ' || n
    FROM generate_series(1, 460) AS n;

    INSERT INTO examinations (id, evidence_id, kind, requested_on, due_on, status, finished_on)
    SELECT n, n, (ARRAY['сравнительная','визуальная','документальная'])[1 + n % 3],
        date '2025-01-02' + ((n - 1) % 420), date '2025-01-12' + ((n - 1) % 420),
        CASE WHEN n % 5 = 0 THEN 'completed' WHEN n % 5 = 1 THEN 'cancelled' ELSE 'pending' END,
        CASE WHEN n % 5 <= 1 THEN date '2025-01-06' + ((n - 1) % 420) END
    FROM generate_series(1, 410) AS n;

    INSERT INTO examination_conclusions (examination_id, summary)
    SELECT id, 'Результат учебного исследования ' || id FROM examinations WHERE status = 'completed';

    INSERT INTO link_reviews (id, episode_low_id, episode_high_id, rationale, opened_at)
    SELECT n, n, n + 84, 'Совпадают признаки в учебном наборе',
        timestamptz '2026-03-01 10:00:00+00' + n * interval '1 hour'
    FROM generate_series(1, 45) AS n;

    UPDATE link_reviews
    SET status = 'closed', closed_at = opened_at + interval '2 days',
        result = (ARRAY['confirmed','rejected','inconclusive'])[1 + (id / 3) % 3],
        comment = 'Проверка завершена на учебных данных'
    WHERE id % 3 <> 0;

    UPDATE evidence
    SET description = description || '. Описание уточнено после сверки карточки.'
    WHERE id % 13 = 0;

    PERFORM setval(pg_get_serial_sequence('cases', 'id'), (SELECT max(id) FROM cases));
    PERFORM setval(pg_get_serial_sequence('scenes', 'id'), (SELECT max(id) FROM scenes));
    PERFORM setval(pg_get_serial_sequence('indicators', 'id'), (SELECT max(id) FROM indicators));
    PERFORM setval(pg_get_serial_sequence('episodes', 'id'), (SELECT max(id) FROM episodes));
    PERFORM setval(pg_get_serial_sequence('evidence', 'id'), (SELECT max(id) FROM evidence));
    PERFORM setval(pg_get_serial_sequence('examinations', 'id'), (SELECT max(id) FROM examinations));
    PERFORM setval(pg_get_serial_sequence('link_reviews', 'id'), (SELECT max(id) FROM link_reviews));
    INSERT INTO seed_history VALUES ('demo-v1');
END;
$$;
