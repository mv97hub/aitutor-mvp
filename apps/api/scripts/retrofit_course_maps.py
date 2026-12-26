"""Attach stored maps to the live research courses that already ask for a map."""

from app.database import SessionLocal
from app.map_retrofit import retrofit_live_map_courses


def main() -> None:
    db = SessionLocal()
    try:
        rows = retrofit_live_map_courses(db)
        db.commit()
    finally:
        db.close()
    for row in rows:
        print(row)


if __name__ == "__main__":
    main()
