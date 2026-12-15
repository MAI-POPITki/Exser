from sqlalchemy import select

from app.core import models  # noqa: F401
from app.core.database import SessionLocal
from app.modules.services.models import Service
from app.modules.services.search import enabled, reindex

if __name__ == "__main__":
    with SessionLocal() as db:
        if not enabled(db):
            raise SystemExit("Проверьте EMBEDDING_MODEL, параметры модели и расширение vector")
        for service_id in db.scalars(select(Service.id)).all():
            service = db.get(Service, service_id, with_for_update=True, populate_existing=True)
            if service:
                if not reindex(db, service):
                    raise SystemExit(f"Ошибка модели при обработке услуги {service_id}")
            db.commit()
