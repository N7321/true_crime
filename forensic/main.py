from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from forensic.catalog import router as catalog_router
from forensic.db import make_engine
from forensic.operations import router as operations_router
from forensic.reporting import router as reporting_router


ERRORS = {
    "23502": (422, "Не хватает обязательных данных."),
    "23503": (409, "Связанная запись отсутствует или используется другими записями."),
    "23505": (409, "Запись с таким ключом уже существует."),
    "23514": (422, "Данные нарушают предметное правило или ограничение."),
    "P0002": (404, "Запись не найдена."),
    "P2001": (409, "Экспертиза уже обработана."),
    "P2002": (409, "Проверка этой связи уже закрыта."),
    "40001": (409, "Конфликт транзакций. Проверьте текущее состояние и повторите операцию."),
    "40P01": (409, "Конфликт блокировок. Повторите операцию."),
    "55P03": (409, "Запись занята другой транзакцией. Повторите операцию позже."),
}


@asynccontextmanager
async def lifespan(app):
    app.state.engine = make_engine()
    try:
        yield
    finally:
        app.state.engine.dispose()


app = FastAPI(title="Учёт криминалистических данных", version="1.0", lifespan=lifespan)
app.include_router(catalog_router)
app.include_router(operations_router)
app.include_router(reporting_router)


@app.exception_handler(DBAPIError)
async def database_error(request: Request, exc: DBAPIError):
    sqlstate = getattr(exc.orig, "sqlstate", "") or ""
    if sqlstate in ERRORS:
        code, message = ERRORS[sqlstate]
    elif not sqlstate or sqlstate.startswith("08"):
        code, message = 503, "База данных временно недоступна."
    else:
        code, message = 500, "Ошибка при выполнении операции базы данных."
    return JSONResponse(status_code=code, content={"detail": message})


@app.get("/health", tags=["Система"])
def health(request: Request):
    with request.app.state.engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok"}
