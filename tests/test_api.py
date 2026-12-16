import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from forensic.db import APP_USER
from forensic.main import app


@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.setenv("DB_USER", APP_USER)
    monkeypatch.setenv("DB_PASSWORD", os.environ["DB_APP_PASSWORD"])
    with TestClient(app) as session:
        yield session


def test_catalog_crud(client, registry):
    data = {"case_number": "T-3", "registered_on": "2025-02-01", "status": "open"}
    response = client.post("/cases", json=data)
    assert response.status_code == 201, response.text
    case_id = response.json()["id"]
    page = client.get("/cases", params={"q": "T-", "limit": 1, "sort": "registered_on", "direction": "desc"}).json()
    assert page["items"][0]["id"] == case_id and page["has_more"]
    assert client.put(f"/cases/{case_id}", json=data | {"status": "closed"}).json()["status"] == "closed"
    assert client.get(f"/cases/{case_id}").status_code == 200
    assert client.delete(f"/cases/{case_id}").status_code == 204
    assert client.get(f"/cases/{case_id}").status_code == 404
    assert client.delete("/cases/1").status_code == 409
    assert client.post("/cases", json=data | {"status": "unknown"}).status_code == 422


def test_episode_transaction(client, registry, episode_payload):
    invalid = episode_payload | {"indicators": [
        {"indicator_id": 1, "rationale": "Допустимый признак"},
        {"indicator_id": 8000, "rationale": "Ссылка отсутствует"},
    ]}
    assert client.post("/episodes", json=invalid).status_code == 409
    with registry.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM forensic.episodes")).scalar_one() == 4
        assert conn.execute(text("SELECT count(*) FROM forensic.episode_indicators")).scalar_one() == 7

    created = client.post("/episodes", json=episode_payload)
    assert created.status_code == 201, created.text
    entity = created.json()
    assert entity["indicators"] == episode_payload["indicators"]
    resource = f"/episodes/{entity['id']}"
    assert client.get(resource).json() == entity
    updated = client.put(resource, json={"category": "изменена", "description": "Уточнение"})
    assert updated.json()["category"] == "изменена"
    assert client.delete(resource).status_code == 204


def test_evidence_transaction_and_examination_lifecycle(client, registry):
    evidence = {
        "episode_id": 1, "inventory_number": "EXP-1", "kind": "документ",
        "collected_on": "2025-01-11", "description": "Учебный образец",
        "examination_kind": "визуальная", "requested_on": "2025-01-12", "due_on": "2025-01-15",
    }
    invalid = client.post("/evidence", json=evidence | {"due_on": "2025-01-11"})
    assert invalid.status_code == 422, invalid.text
    with registry.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM forensic.evidence")).scalar_one() == 0
        assert conn.execute(text("SELECT count(*) FROM forensic.audit_log")).scalar_one() == 0

    result = client.post("/evidence", json=evidence)
    assert result.status_code == 201, result.text
    exam_id = result.json()["examination"]["id"]
    evidence_id = result.json()["evidence"]["id"]
    assert client.patch(f"/evidence/{evidence_id}", json={"description": "Уточнено"}).status_code == 200

    complete = f"/examinations/{exam_id}/complete"
    body = {"summary": "Учебное заключение", "finished_on": "2025-01-14"}
    assert client.post(complete, json=body | {"finished_on": "2025-01-11"}).status_code == 422
    assert client.get(f"/examinations/{exam_id}").json()["status"] == "pending"
    completed = client.post(complete, json=body)
    assert completed.status_code == 200, completed.text
    assert completed.json()["conclusion"] == body["summary"]
    assert client.post(complete, json=body).status_code == 409
    assert client.post(f"/examinations/{exam_id}/cancel", json={"finished_on": "2025-01-14"}).status_code == 409


def test_review_canonical_pair_and_closure(client, registry):
    body = {"first_episode_id": 2, "second_episode_id": 1, "rationale": "Общий учебный признак"}
    response = client.post("/reviews", json=body)
    assert response.status_code == 201, response.text
    review = response.json()
    assert (review["episode_low_id"], review["episode_high_id"]) == (1, 2)
    assert client.post("/reviews", json=body | {"first_episode_id": 1, "second_episode_id": 2}).status_code == 409
    path = f"/reviews/{review['id']}/close"
    result = client.post(path, json={"result": "confirmed", "comment": "Обоснование"})
    assert result.status_code == 200 and result.json()["status"] == "closed"
    assert client.post(path, json={"result": "rejected", "comment": "Повтор"}).status_code == 409
