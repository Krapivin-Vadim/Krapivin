import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from orders.db import Base, get_session
from orders.main import app


@pytest.fixture
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_session():
        with TestSession() as session:
            yield session

    app.dependency_overrides[get_session] = override_get_session
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture
def order_payload():
    return {"account_id": 1, "item": "Ноутбук", "quantity": 2}


@pytest.fixture(autouse=True)
def accounts_stub(monkeypatch):
    """Сосед «жив» и знает любого клиента: тесты заказов не ходят в сеть."""

    def fake_get(url, **kwargs):
        return httpx.Response(200, json={}, request=httpx.Request("GET", url))

    monkeypatch.setattr("orders.accounts_client.httpx.get", fake_get)
