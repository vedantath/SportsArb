from sqlmodel import SQLModel, create_engine
from sqlalchemy.engine import Engine
from .settings import settings

engine: Engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True)

def init_db() -> None:
    SQLModel.metadata.create_all(engine)
