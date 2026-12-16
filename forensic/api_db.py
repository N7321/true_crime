from typing import Annotated, Literal

from fastapi import Depends, HTTPException, Query, Request
from sqlalchemy import text
from sqlalchemy.engine import Connection


def transaction(request: Request):
    with request.app.state.engine.begin() as conn:
        conn.exec_driver_sql("SET LOCAL lock_timeout = '4s'")
        yield conn


DB = Annotated[Connection, Depends(transaction, scope="function")]


class Paging:
    def __init__(
        self,
        limit: Annotated[int, Query(ge=1, le=100)] = 25,
        offset: Annotated[int, Query(ge=0, le=2**31 - 1)] = 0,
    ):
        self.limit = limit
        self.offset = offset


Pagination = Annotated[Paging, Depends()]
SortDirection = Literal["asc", "desc"]


def page(conn, query, params, paging):
    rows = conn.execute(
        text(query),
        params | {"limit": paging.limit + 1, "offset": paging.offset},
    ).mappings().all()
    return {
        "items": [dict(row) for row in rows[:paging.limit]],
        "limit": paging.limit,
        "offset": paging.offset,
        "has_more": len(rows) > paging.limit,
    }


def one(conn, query, values):
    row = conn.execute(text(query), values).mappings().one_or_none()
    if row is None:
        raise HTTPException(404, "Запись не найдена")
    return dict(row)


def collection(conn, query, paging, filters, sort, direction, sort_columns):
    if sort not in sort_columns:
        raise HTTPException(422, f"Доступные поля сортировки: {', '.join(sort_columns)}")
    expressions = [expression for expression, value in filters.values() if value is not None]
    where = f" WHERE {' AND '.join(expressions)}" if expressions else ""
    order = f"{sort_columns[sort]} {direction}, t.id {direction}"
    return page(
        conn, f"{query}{where} ORDER BY {order} LIMIT :limit OFFSET :offset",
        {key: value for key, (_, value) in filters.items() if value is not None},
        paging,
    )
