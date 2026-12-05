"""SQLAlchemy 2.x storage, used automatically when SQLAlchemy is installed."""
from sqlalchemy import JSON, create_engine, delete, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column


class Base(DeclarativeBase):
    pass


class Metric(Base):
    __tablename__ = "metrics_orm"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    payload: Mapped[dict] = mapped_column(JSON)


class Decision(Base):
    __tablename__ = "decisions_orm"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    payload: Mapped[dict] = mapped_column(JSON)


class SqlAlchemyRepo:
    backend = "SQLAlchemy"

    def __init__(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.engine = create_engine(f"sqlite:///{path.as_posix()}", connect_args={"check_same_thread": False})
        Base.metadata.create_all(self.engine)
        self.reset()

    def reset(self):
        with Session(self.engine) as s, s.begin():
            s.execute(delete(Metric))
            s.execute(delete(Decision))

    def _add(self, model, row):
        with Session(self.engine) as s, s.begin():
            s.add(model(payload=row))

    def _last(self, model, limit):
        with Session(self.engine) as s:
            rows = s.scalars(select(model).order_by(model.id.desc()).limit(limit)).all()
            return [r.payload for r in rows][::-1]

    def add_metric(self, row):
        self._add(Metric, row)

    def add_decision(self, row):
        self._add(Decision, row)

    def metrics(self, limit=120):
        return self._last(Metric, limit)

    def decisions(self, limit=40):
        return self._last(Decision, limit)
