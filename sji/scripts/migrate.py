import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "sji.db"
SQL_PATH = ROOT / "migrations" / "001_init.sql"


def run() -> None:
    script = SQL_PATH.read_text(encoding="utf-8")
    connection = sqlite3.connect(DB_PATH)
    try:
        connection.executescript(script)
        connection.commit()
    finally:
        connection.close()
    print("Таблицы проверены:", DB_PATH)


if __name__ == "__main__":
    run()