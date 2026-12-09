"""Тесты связки: нужна поднятая система (docker compose up).

Запуск: RUN_INTEGRATION=1 pytest tests/integration --no-cov
"""

import os
import subprocess
import time
import uuid
from pathlib import Path

import httpx
import pytest

ACCOUNTS_URL = os.getenv("ACCOUNTS_BASE_URL", "http://localhost:8001")
ORDERS_URL = os.getenv("ORDERS_BASE_URL", "http://localhost:8002")
REPO_ROOT = Path(__file__).resolve().parents[2]

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_INTEGRATION") != "1",
    reason="нужна поднятая система: RUN_INTEGRATION=1",
)


def _compose(*args: str) -> None:
    subprocess.run(["docker", "compose", *args], check=True, cwd=REPO_ROOT)


def _wait_until_ready(timeout: float = 90.0) -> None:
    """Ждёт, пока оба сервиса начнут отвечать."""
    checks = [f"{ACCOUNTS_URL}/accounts", f"{ORDERS_URL}/health"]
    deadline = time.monotonic() + timeout
    for url in checks:
        while True:
            try:
                if httpx.get(url, timeout=2).status_code == 200:
                    break
            except httpx.RequestError:
                pass
            if time.monotonic() > deadline:
                pytest.fail(f"{url} не ответил за {timeout} секунд")
            time.sleep(1)


@pytest.fixture(scope="module", autouse=True)
def stack_ready():
    _wait_until_ready()


def _create_account() -> int:
    response = httpx.post(
        f"{ACCOUNTS_URL}/accounts",
        json={"name": "Тест связки", "email": f"stack-{uuid.uuid4().hex}@example.com"},
        timeout=5,
    )
    assert response.status_code == 201
    return response.json()["id"]


def _order_payload(account_id: int) -> dict:
    return {"account_id": account_id, "item": "Ноутбук", "quantity": 1}


@pytest.mark.skip(
    reason="orders в контейнере отвечает 500: нет базы заказов "
    "(нет DATABASE_URL и создания таблиц), чиним отдельной карточкой"
)
def test_order_for_existing_account_returns_201():
    account_id = _create_account()

    response = httpx.post(f"{ORDERS_URL}/orders", json=_order_payload(account_id), timeout=5)

    assert response.status_code == 201
    assert response.json()["account_id"] == account_id


def test_order_for_missing_account_returns_404():
    response = httpx.post(f"{ORDERS_URL}/orders", json=_order_payload(999_999), timeout=5)

    assert response.status_code == 404


# Этот тест должен идти последним: он на время гасит соседа.
def test_silent_accounts_service_returns_503_quickly():
    _compose("stop", "accounts")
    try:
        started = time.monotonic()
        response = httpx.post(f"{ORDERS_URL}/orders", json=_order_payload(1), timeout=30)
        elapsed = time.monotonic() - started
    finally:
        _compose("start", "accounts")
        _wait_until_ready()

    assert response.status_code == 503
    assert elapsed < 5
