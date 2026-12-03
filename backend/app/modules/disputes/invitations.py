from datetime import UTC, datetime
from hashlib import sha256

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError
from app.modules.disputes.models import ModeratorInvite
from app.modules.users.models import User


def activate(db: Session, user: User, code: str) -> None:
    if user.email.endswith("@exser.local"):
        raise ForbiddenError("Для активации войдите в свой аккаунт Exser.")
    digest = sha256(code.encode("utf-8")).hexdigest()
    invite = db.scalar(
        select(ModeratorInvite)
        .where(ModeratorInvite.digest == digest)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    now = datetime.now(UTC)
    if invite is None or invite.expires_at <= now:
        raise BadRequestError("Код неверный или срок его действия истёк.")
    if invite.claimed_at is not None:
        if invite.claimed_by_id == user.id and user.can_moderate_disputes:
            return
        raise ConflictError("Этот код уже использован.")
    invite.claimed_at = now
    invite.claimed_by_id = user.id
    user.can_moderate_disputes = True
    db.commit()
