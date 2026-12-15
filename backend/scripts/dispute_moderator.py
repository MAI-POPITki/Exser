"""Grant or revoke access for an existing account from a trusted server shell."""

from argparse import ArgumentParser
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe

from sqlalchemy import select

from app.core import models  # noqa: F401
from app.core.database import SessionLocal
from app.modules.disputes.models import ModeratorInvite
from app.modules.users.models import User


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("grant", "revoke", "invite"))
    parser.add_argument("email", nargs="?")
    args = parser.parse_args()
    if args.action == "invite":
        if args.email:
            parser.error("Адрес для одноразового кода не используется")
        code = token_urlsafe(32)
        with SessionLocal() as db:
            db.add(
                ModeratorInvite(
                    digest=sha256(code.encode()).hexdigest(),
                    expires_at=datetime.now(UTC) + timedelta(hours=1),
                )
            )
            db.commit()
        print(code)
        return
    if not args.email:
        parser.error("Укажите почту")
    email = args.email.strip().lower()
    if args.action == "grant" and email.endswith("@exser.local"):
        parser.error("Demo accounts cannot review disputes.")
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            parser.error("Account not found.")
        if args.action == "grant" and not user.is_active:
            parser.error("Account is inactive.")
        user.can_moderate_disputes = args.action == "grant"
        db.commit()
    print("Dispute permissions updated.")


if __name__ == "__main__":
    main()
