"""Run only while both application processes are stopped."""

import argparse
from datetime import UTC, datetime

from backend.db.seed import ANCHOR, require_testing, reset_and_seed, seed_analytics
from backend.services.attachments import cleanup_testing


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-reset", action="store_true", required=True)
    parser.add_argument(
        "--today", action="store_true", help="Use today's UTC date instead of the fixed anchor"
    )
    parser.add_argument(
        "--analytics", action="store_true", help="Include the additional analytics examples"
    )
    args = parser.parse_args()
    require_testing()
    from backend.db.session import SessionLocal

    anchor = (
        datetime.now(UTC).replace(hour=12, minute=0, second=0, microsecond=0)
        if args.today
        else ANCHOR
    )
    with SessionLocal.begin() as db:
        reset_and_seed(db, anchor)
        if args.analytics:
            seed_analytics(db, anchor)
    cleanup_testing()
    print(f"Testing database reset and seeded. Anchor: {anchor.isoformat()}")


if __name__ == "__main__":
    main()
