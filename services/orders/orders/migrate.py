"""Применение миграций из установленного пакета.

Запуск (из окружения нужной версии):
    python -m orders.migrate upgrade head
    python -m orders.migrate current
    python -m orders.migrate downgrade 0001
"""

import argparse
import logging
import sys
from pathlib import Path

from alembic import command
from alembic.config import Config

from orders.config import settings


def make_config(url: str | None = None) -> Config:
    """Настройки Alembic собираются в коде: ini-файл в wheel не попадает."""
    url = url or settings.database_url
    cfg = Config(stdout=sys.stdout)
    cfg.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
    # '%' в ini-значениях нужно удваивать (пароль в адресе может содержать '%')
    cfg.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    return cfg


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m orders.migrate")
    parser.add_argument(
        "action",
        choices=["upgrade", "downgrade", "stamp", "current"],
        nargs="?",
        default="upgrade",
    )
    parser.add_argument("revision", nargs="?", default=None)
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")
    cfg = make_config()

    if args.action == "current":
        command.current(cfg, verbose=True)
        return
    revision = args.revision or ("head" if args.action in ("upgrade", "stamp") else None)
    if revision is None:
        parser.error("для downgrade нужно указать ревизию")
    getattr(command, args.action)(cfg, revision)


if __name__ == "__main__":
    main()
