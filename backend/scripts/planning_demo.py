"""Populate tomorrow's FreeSlot demo after seed, only for local demonstrations."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.core import models  # noqa: F401
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.modules.marketplace.availability import SlotInput, add_slot
from app.modules.marketplace.models import AvailabilitySlot
from app.modules.services.models import Service
from app.modules.users.models import User

if __name__ == "__main__":
    if get_settings().PRODUCTION:
        raise SystemExit("Только для демобазы")
    day = datetime.now(ZoneInfo("Europe/Moscow")) + timedelta(days=1)
    with SessionLocal() as db:
        provider = db.scalar(select(User).where(User.email == "provider@exser.local"))
        if not provider:
            raise SystemExit("Сначала запустите scripts.seed")
        for hour, title in [
            (10, "Замена смесителя на кухне или в ванной"),
            (12, "Устранение засора раковины и ванны"),
        ]:
            service = db.scalar(
                select(Service).where(
                    Service.provider_user_id == provider.id, Service.title == title
                )
            )
            start = day.replace(hour=hour, minute=0, second=0, microsecond=0)
            end = start + timedelta(hours=1)
            if not service or db.scalar(
                select(AvailabilitySlot.id)
                .where(
                    AvailabilitySlot.provider_id == provider.id,
                    AvailabilitySlot.starts_at < end,
                    AvailabilitySlot.ends_at > start,
                )
                .limit(1)
            ):
                print("Пропущено", title)
                continue
            add_slot(
                SlotInput(starts_at=start, ends_at=end, service_id=service.id, discount_pct=20),
                provider,
                db,
            )
            print(start, title)
