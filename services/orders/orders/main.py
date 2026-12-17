"""Точка входа сервиса заказов.

Запуск вручную:
    uvicorn orders.main:app --reload --port 8002
"""

from importlib.metadata import version

from fastapi import FastAPI

from orders.api import router
from orders.config import settings
from orders.schemas import HealthRead

app = FastAPI(
    title="Сервис заказов",
    description="Сервис для создания и просмотра заказов клиентов.",
    version="0.1.0",
)

app.include_router(router)


@app.get("/health", response_model=HealthRead, tags=["Служебное"], summary="Жив ли сервис")
def health() -> HealthRead:
    return HealthRead(status="ok", service=settings.service_name, version=version("orders"))
