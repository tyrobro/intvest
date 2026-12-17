from sqlalchemy import create_engine, text

from app.db import get_engine
from app.models import Base


def create_database_if_missing():
    url = get_engine().url
    # Connect to the built-in "postgres" database to create ours.
    admin = create_engine(url.set(database="postgres"),
                          isolation_level="AUTOCOMMIT")
    with admin.connect() as db:
        exists = db.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"),
            {"name": url.database})
        if not exists:
            db.execute(text(f'CREATE DATABASE "{url.database}"'))
            print(f"Created database {url.database}.")
    admin.dispose()


create_database_if_missing()
Base.metadata.create_all(get_engine())
print("Database tables are ready.")