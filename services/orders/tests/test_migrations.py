from alembic import command
from sqlalchemy import create_engine, inspect, text

from orders.migrate import make_config

OLD_COLUMNS = {"id", "account_id", "item", "quantity", "created_at"}


def _url(tmp_path) -> str:
    return f"sqlite:///{tmp_path / 'migrations.db'}"


def test_upgrade_head_creates_schema(tmp_path):
    url = _url(tmp_path)
    command.upgrade(make_config(url), "head")

    columns = {c["name"] for c in inspect(create_engine(url)).get_columns("orders")}
    assert OLD_COLUMNS | {"comment"} <= columns


def test_previous_code_works_on_new_schema(tmp_path):
    """Старый код не знает про comment: вставка и чтение без него должны работать."""
    url = _url(tmp_path)
    command.upgrade(make_config(url), "head")

    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO orders (account_id, item, quantity) VALUES (1, 'x', 1)"))
        row = conn.execute(
            text("SELECT id, account_id, item, quantity, created_at FROM orders")
        ).one()
    assert row.item == "x"


def test_downgrade_to_base_removes_table(tmp_path):
    url = _url(tmp_path)
    cfg = make_config(url)
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")

    assert "orders" not in inspect(create_engine(url)).get_table_names()


def test_comment_is_optional_in_api(client, order_payload):
    created = client.post("/orders", json=order_payload)
    assert created.status_code == 201
    assert created.json()["comment"] is None

    with_comment = client.post("/orders", json={**order_payload, "comment": "позвонить"})
    assert with_comment.json()["comment"] == "позвонить"