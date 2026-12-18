import pytest
from alembic import command
from sqlalchemy import create_engine, inspect, text

from orders.migrate import main, make_config

OLD_COLUMNS = {"id", "account_id", "item", "quantity", "created_at"}


@pytest.fixture
def db_url(tmp_path, monkeypatch):
    """Временная SQLite-база; настройки приложения тоже смотрят на неё."""
    url = f"sqlite:///{tmp_path / 'migrations.db'}"
    monkeypatch.setattr("orders.migrate.settings.database_url", url)
    return url


@pytest.fixture
def engine(db_url):
    engine = create_engine(db_url)
    yield engine
    engine.dispose()


def test_upgrade_head_creates_schema(db_url, engine):
    command.upgrade(make_config(db_url), "head")

    columns = {c["name"] for c in inspect(engine).get_columns("orders")}
    assert OLD_COLUMNS | {"comment"} <= columns


def test_previous_code_works_on_new_schema(db_url, engine):
    """Старый код не знает про comment: вставка и чтение без него должны работать."""
    command.upgrade(make_config(db_url), "head")

    with engine.begin() as conn:
        conn.execute(text("INSERT INTO orders (account_id, item, quantity) VALUES (1, 'x', 1)"))
        row = conn.execute(
            text("SELECT id, account_id, item, quantity, created_at FROM orders")
        ).one()
    assert row.item == "x"


def test_downgrade_to_base_removes_table(db_url, engine):
    cfg = make_config(db_url)
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")

    assert "orders" not in inspect(engine).get_table_names()


def test_version_table_is_separate_from_other_services(db_url, engine):
    command.upgrade(make_config(db_url), "head")

    tables = set(inspect(engine).get_table_names())
    assert "alembic_version_orders" in tables
    assert "alembic_version" not in tables


def test_cli_upgrade_current_downgrade_stamp(db_url, engine, capsys):
    main(["upgrade", "head"])
    assert "comment" in {c["name"] for c in inspect(engine).get_columns("orders")}

    main(["current"])
    assert "0002" in capsys.readouterr().out

    main(["downgrade", "0001"])
    assert "comment" not in {c["name"] for c in inspect(engine).get_columns("orders")}

    main(["stamp", "head"])


def test_cli_downgrade_requires_revision(db_url):
    with pytest.raises(SystemExit):
        main(["downgrade"])


def test_comment_is_optional_in_api(client, order_payload):
    created = client.post("/orders", json=order_payload)
    assert created.status_code == 201
    assert created.json()["comment"] is None

    with_comment = client.post("/orders", json={**order_payload, "comment": "позвонить"})
    assert with_comment.json()["comment"] == "позвонить"
