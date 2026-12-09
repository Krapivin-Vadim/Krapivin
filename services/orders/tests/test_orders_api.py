"""Тесты запросов к сервису заказов."""

import httpx
import pytest

from orders.config import settings


def test_create_order_returns_201(client, order_payload):
    response = client.post("/orders", json=order_payload)

    assert response.status_code == 201
    body = response.json()
    assert body["id"] > 0
    assert body["account_id"] == order_payload["account_id"]
    assert body["item"] == order_payload["item"]
    assert body["quantity"] == order_payload["quantity"]
    assert body["created_at"]


@pytest.mark.parametrize(
    "broken_field",
    [
        {"quantity": 0},
        {"quantity": -1},
        {"item": ""},
        {"account_id": "не-число"},
    ],
)
def test_invalid_payload_returns_422(client, order_payload, broken_field):
    payload = order_payload | broken_field

    response = client.post("/orders", json=payload)

    assert response.status_code == 422


@pytest.mark.parametrize("missing", ["account_id", "item", "quantity"])
def test_missing_field_returns_422(client, order_payload, missing):
    payload = {k: v for k, v in order_payload.items() if k != missing}

    response = client.post("/orders", json=payload)

    assert response.status_code == 422


def _create_orders(client, order_payload, account_id, count):
    """Создаёт count заказов клиента и возвращает их карточки."""
    return [
        client.post(
            "/orders",
            json=order_payload | {"account_id": account_id, "item": f"Товар {account_id}-{number}"},
        ).json()
        for number in range(count)
    ]


def test_list_returns_only_orders_of_this_account(client, order_payload):
    mine = _create_orders(client, order_payload, account_id=1, count=2)
    _create_orders(client, order_payload, account_id=2, count=3)

    response = client.get("/orders", params={"account_id": 1})

    assert response.status_code == 200
    assert [order["id"] for order in response.json()] == [order["id"] for order in mine]
    assert all(order["account_id"] == 1 for order in response.json())


def test_list_returns_orders_in_creation_order(client, order_payload):
    created = _create_orders(client, order_payload, account_id=1, count=3)

    response = client.get("/orders", params={"account_id": 1})

    assert [order["id"] for order in response.json()] == [order["id"] for order in created]


def test_list_is_empty_for_account_without_orders(client, order_payload):
    _create_orders(client, order_payload, account_id=1, count=2)

    response = client.get("/orders", params={"account_id": 2})

    assert response.status_code == 200
    assert response.json() == []


def test_list_supports_limit_and_offset(client, order_payload):
    created = _create_orders(client, order_payload, account_id=1, count=5)

    response = client.get("/orders", params={"account_id": 1, "limit": 2, "offset": 1})

    assert response.status_code == 200
    assert [order["id"] for order in response.json()] == [created[1]["id"], created[2]["id"]]


@pytest.mark.parametrize(
    "params",
    [
        {},
        {"account_id": "не-число"},
        {"account_id": 1, "limit": 0},
        {"account_id": 1, "limit": 201},
        {"account_id": 1, "offset": -1},
    ],
)
def test_list_invalid_params_returns_422(client, params):
    response = client.get("/orders", params=params)

    assert response.status_code == 422


def test_get_orders_returns_200(client, order_payload):
    created = client.post("/orders", json=order_payload).json()

    response = client.get(f"/orders/{created['id']}")

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == created["id"]
    assert body["account_id"] == order_payload["account_id"]
    assert body["item"] == order_payload["item"]
    assert body["quantity"] == order_payload["quantity"]


def test_read_missing_order_returns_404(client):
    response = client.get("/orders/99999")

    assert response.status_code == 404
    assert "99999" in response.json()["detail"]


@pytest.mark.parametrize(
    "error",
    [
        httpx.ConnectError("нет соединения"),
        httpx.ConnectTimeout("не дождались соединения"),
        httpx.ReadTimeout("сосед молчит"),
    ],
)
def test_silent_accounts_service_returns_503(client, order_payload, monkeypatch, error):
    def broken_get(url, **kwargs):
        raise error

    monkeypatch.setattr("orders.accounts_client.httpx.get", broken_get)

    response = client.post("/orders", json=order_payload)

    assert response.status_code == 503
    assert "не отвечает" in response.json()["detail"]


def test_order_is_not_saved_when_accounts_service_is_silent(client, order_payload, monkeypatch):
    def broken_get(url, **kwargs):
        raise httpx.ConnectError("нет соединения")

    monkeypatch.setattr("orders.accounts_client.httpx.get", broken_get)
    client.post("/orders", json=order_payload)

    response = client.get("/orders", params={"account_id": order_payload["account_id"]})

    assert response.json() == []


def test_accounts_call_uses_timeout_from_settings(client, order_payload, monkeypatch):
    seen = {}

    def spy_get(url, **kwargs):
        seen.update(kwargs)
        return httpx.Response(200, json={}, request=httpx.Request("GET", url))

    monkeypatch.setattr("orders.accounts_client.httpx.get", spy_get)

    client.post("/orders", json=order_payload)

    assert seen["timeout"] == settings.accounts_timeout_seconds
