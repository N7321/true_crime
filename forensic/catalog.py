from typing import Annotated

from fastapi import APIRouter, Query, Response

from forensic.api_db import DB, Pagination, SortDirection, collection, one
from forensic.schemas import Case, CaseInput, EntityId, Indicator, IndicatorInput, Page, Scene, SceneInput


router = APIRouter(tags=["Справочники"])


def register_catalog(table, schema, output_model, sorted_fields, filter_columns):
    path = "/" + table
    item_path = path + "/{entity_id}"
    table_name = "forensic." + table
    fields = list(schema.model_fields)
    cols = ", ".join(fields)
    params = ", ".join(f":{field}" for field in fields)
    assignments = ", ".join(f"{field}=:{field}" for field in fields)
    sort_columns = {field: f"t.{field}" for field in sorted_fields}
    filter_expression = "(" + " OR ".join(f"strpos(lower(t.{field}), lower(:q)) > 0" for field in filter_columns) + ")"

    @router.get(path, response_model=Page[output_model], summary=f"Список {table}")
    def list_items(
        conn: DB, paging: Pagination, sort: str = "id", direction: SortDirection = "asc",
        q: Annotated[str | None, Query(min_length=1, max_length=160)] = None,
    ):
        return collection(
            conn, f"SELECT * FROM {table_name} t", paging,
            {"q": (filter_expression, q)}, sort, direction, sort_columns,
        )

    @router.get(item_path, response_model=output_model, summary=f"Карточка {table}")
    def get_item(conn: DB, entity_id: EntityId):
        return one(conn, f"SELECT * FROM {table_name} WHERE id=:id", {"id": entity_id})

    @router.post(path, response_model=output_model, status_code=201, summary=f"Создать {table}")
    def create_item(conn: DB, body: schema):
        return one(conn, f"INSERT INTO {table_name} ({cols}) VALUES ({params}) RETURNING *", body.model_dump())

    @router.put(item_path, response_model=output_model, summary=f"Обновить {table}")
    def replace_item(conn: DB, entity_id: EntityId, body: schema):
        return one(
            conn, f"UPDATE {table_name} SET {assignments} WHERE id=:id RETURNING *",
            body.model_dump() | {"id": entity_id},
        )

    @router.delete(item_path, status_code=204, summary=f"Удалить {table}")
    def delete_item(conn: DB, entity_id: EntityId):
        one(conn, f"DELETE FROM {table_name} WHERE id=:id RETURNING id", {"id": entity_id})
        return Response(status_code=204)


register_catalog("cases", CaseInput, Case, ("id", "case_number", "registered_on", "status"), ("case_number", "status"))
register_catalog("scenes", SceneInput, Scene, ("id", "address", "district", "place_type"), ("address", "district", "place_type"))
register_catalog("indicators", IndicatorInput, Indicator, ("id", "name", "category"), ("name", "category"))
