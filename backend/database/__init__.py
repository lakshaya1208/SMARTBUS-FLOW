import os


def get_repository(path):
    if os.getenv("SMARTBUS_DB") == "sqlite3":
        from .sqlite_repo import SqliteRepo
        return SqliteRepo(path)
    try:
        from .sqlalchemy_repo import SqlAlchemyRepo
    except ImportError:
        from .sqlite_repo import SqliteRepo
        return SqliteRepo(path)
    return SqlAlchemyRepo(path)
