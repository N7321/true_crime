from decimal import Decimal

from sqlalchemy import text


JAN = "2025-01-01T00:00:00Z"
MAR = "2025-03-01T00:00:00Z"


def test_case_overview_and_unused_indicators(client, registry):
    with registry.begin() as conn:
        conn.execute(text("""
            INSERT INTO forensic.cases (case_number, registered_on, status) VALUES ('EMPTY','2025-02-01','open')
        """))
    cases = client.get("/reports/case-overview").json()["items"]
    assert [(row["case_number"], row["episode_count"]) for row in cases] == [
        ("EMPTY", 0), ("T-2", 2), ("T-1", 2),
    ]
    assert cases[0]["last_episode_at"] is None
    assert [row["id"] for row in client.get("/reports/unused-indicators").json()["items"]] == [4]


def test_matching_uses_count_and_explains_shared_indicators(client, registry):
    created = client.post("/reviews", json={"first_episode_id": 1, "second_episode_id": 2, "rationale": "A, B"})
    assert created.status_code == 201
    url = "/reports/matches/1"
    result = client.get(url)
    assert result.status_code == 200, result.text
    rows = result.json()["items"]
    assert [(row["episode_id"], row["shared_count"], row["rank"]) for row in rows] == [(2, 2, 1), (3, 1, 2)]
    assert [indicator["id"] for indicator in rows[0]["shared_indicators"]] == [1, 2]
    assert rows[0]["review_id"] == created.json()["id"]
    assert rows[1]["review_id"] is None
    assert [row["episode_id"] for row in client.get(url, params={"district": "Западный"}).json()["items"]] == [3]
    assert client.get(url, params={"min_shared": 2, "limit": 1}).json()["has_more"] is False
    assert client.get(url, params={"limit": 1, "offset": 1}).json()["items"][0]["episode_id"] == 3
    assert client.get("/reports/matches/9999").status_code == 404


def test_district_indicators(client, registry):
    result = client.get("/reports/district-indicators", params={"occurred_from": JAN, "occurred_to": MAR})
    assert result.status_code == 200, result.text
    assert [(row["district"], row["indicator_id"], row["episode_count"]) for row in result.json()["items"]] == [
        ("Северный", 1, 2), ("Северный", 2, 2),
    ]


def test_monthly_district_activity_retains_empty_months(client, registry):
    result = client.get("/reports/monthly-district-activity", params={
        "from_month": "2025-01-01", "until_month": "2025-04-01", "district": "Северный",
    })
    assert result.status_code == 200, result.text
    assert [(r["episode_count"], r["case_count"], r["month_delta"], r["cumulative_episodes"])
            for r in result.json()["items"]] == [(2, 2, None, 2), (0, 0, -2, 2), (0, 0, 0, 2)]


def test_review_outcomes_by_opening_month(client, registry):
    with registry.begin() as conn:
        conn.execute(text("""
            INSERT INTO forensic.link_reviews
                (episode_low_id, episode_high_id, rationale, opened_at, status, closed_at, result, comment)
            VALUES (1, 2, 'A', '2025-01-10T09:00:00Z', 'closed', '2025-02-01T09:00:00Z', 'confirmed', 'Учебный итог'),
                   (2, 3, 'A', '2025-01-11T09:00:00Z', 'pending', NULL, NULL, NULL),
                   (3, 4, 'B', '2025-02-04T09:00:00Z', 'pending', NULL, NULL, NULL)
        """))
    result = client.get("/reports/review-outcomes", params={"opened_from": JAN, "opened_to": MAR})
    assert result.status_code == 200, result.text
    january, february = result.json()["items"]
    assert (january["started"], january["pending"], january["closed"], january["confirmed"]) == (2, 1, 1, 1)
    assert Decimal(january["confirmed_percent"]) == 100
    assert Decimal(january["mean_hours_to_close"]) == 22 * 24
    assert february["confirmed_percent"] is None and february["cumulative_closed"] == 1
    pending = client.get("/reports/pending-reviews", params={"opened_before": "2025-02-01T00:00:00Z"})
    assert [(r["episode_low_id"], r["shared_count"]) for r in pending.json()["items"]] == [(2, 1)]


def test_examination_queue_and_register(client, registry):
    result = client.post("/evidence", json={
        "episode_id": 1, "inventory_number": "R-1", "kind": "документ",
        "collected_on": "2025-01-11", "description": "Учебный документ",
        "examination_kind": "визуальная", "requested_on": "2025-01-12", "due_on": "2025-01-15",
    })
    assert result.status_code == 201, result.text
    overdue = client.get("/reports/overdue-examinations", params={"as_of": "2025-01-20", "kind": "визуальная"})
    assert overdue.status_code == 200, overdue.text
    assert [(r["inventory_number"], r["overdue_days"]) for r in overdue.json()["items"]] == [("R-1", 5)]
    register = client.get("/reports/examination-register", params={"case_id": 1})
    assert [(r["inventory_number"], r["conclusion"]) for r in register.json()["items"]] == [("R-1", None)]


def test_monthly_summary_refresh_under_api_role(client, registry, episode_payload):
    assert client.post("/reports/monthly-summary/refresh").status_code == 204
    before = sum(row["episode_count"] for row in client.get("/reports/monthly-summary").json()["items"])
    assert before == 4
    assert client.post("/episodes", json=episode_payload).status_code == 201
    assert sum(row["episode_count"] for row in client.get("/reports/monthly-summary").json()["items"]) == before
    assert client.post("/reports/monthly-summary/refresh").status_code == 204
    assert sum(row["episode_count"] for row in client.get("/reports/monthly-summary").json()["items"]) == 5
