"""Grant or revoke access for an existing account from a trusted server shell."""

from argparse import ArgumentParser

from sqlalchemy import select

from app.core.database import SessionLocal
from app.modules.users.models import User


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("grant", "revoke"))
    parser.add_argument("email")
    args = parser.parse_args()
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
