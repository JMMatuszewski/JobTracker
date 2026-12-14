"""CSV transfers editable fields only. Validation never writes to the database."""

import csv
import json
import re
from collections.abc import Iterable
from datetime import date
from decimal import Decimal
from io import StringIO
from typing import Any

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.models.tracking import JobOffer
from backend.models.user import User
from backend.schemas.tracking import ContractInput, OfferInput
from backend.services.offers import GROUPS, begin_batch, persist, serialize
from shared.validation import field_error

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 1000
csv.field_size_limit(MAX_BYTES)
FIELDS = tuple(OfferInput.model_fields)
REQUIRED = {"title", "company", "url"}
ARRAYS = {*GROUPS, "required_technologies", "optional_technologies", "contracts"}
DANGER = re.compile(r"^[\s\x00-\x1f\ufeff]*[=+\-@\uff1d\uff0b\uff0d\uff20]|^[\t\r\n]")


def protect(value: str) -> str:
    return "'" + value if value.startswith("'") or DANGER.match(value) else value


def unprotect(value: str) -> str:
    if value.startswith("'") and (value.startswith("''") or DANGER.match(value[1:])):
        return value[1:]
    return value


def export_csv(db: Session, offers: Iterable[JobOffer]) -> bytes:
    output = StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=FIELDS)
    writer.writeheader()
    for offer in offers:
        data = serialize(db, offer)
        # Filters use effective availability. Transfer the underlying editable value.
        data["availability"] = offer.availability
        data["contracts"] = [
            {k: c[k] for k in ContractInput.model_fields} for c in data["contracts"]
        ]
        row = {}
        for name in FIELDS:
            value = data[name]
            if name in ARRAYS:
                value = json.dumps(value, ensure_ascii=False, default=str, separators=(",", ":"))
            row[name] = protect(value) if isinstance(value, str) else value
        writer.writerow(row)
    return output.getvalue().encode("utf-8-sig")


def parse_file(raw: bytes) -> tuple[list[str], list[list[str]]]:
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, "CSV exceeds 5 MiB")
    try:
        text = raw.decode("utf-8-sig")
        if "\0" in text:
            raise HTTPException(422, "Malformed CSV")
        reader = csv.reader(StringIO(text, newline=""), strict=True)
        headers = next(reader, [])
        if not headers or not REQUIRED.issubset(headers):
            raise HTTPException(422, "CSV requires title, company and url headers")
        if len(set(headers)) != len(headers):
            raise HTTPException(422, "Duplicate CSV headers")
        if set(headers).difference(FIELDS):
            raise HTTPException(422, "Unsupported CSV headers")
        rows = []
        for row in reader:
            if len(rows) >= MAX_ROWS:
                raise HTTPException(413, "CSV exceeds 1000 data rows")
            rows.append(row)
        if not rows:
            raise HTTPException(422, "CSV contains no data rows")
        return headers, rows
    except UnicodeDecodeError:
        raise HTTPException(422, "CSV must be UTF-8") from None
    except csv.Error:
        raise HTTPException(422, "Malformed CSV") from None


def parse_row(headers: list[str], row: list[str]) -> OfferInput:
    if len(row) != len(headers):
        raise ValueError("Column count differs from header.")
    values = {}
    for name, value in zip(headers, row, strict=True):
        if not value and name not in REQUIRED:
            continue
        if name in ARRAYS:
            try:
                items = json.loads(value, parse_float=Decimal)
                if not isinstance(items, list):
                    raise ValueError
                # Reject escaped lone surrogate characters before SQLite encoding.
                json.dumps(items, ensure_ascii=False, allow_nan=False, default=str).encode()
            except ValueError, RecursionError, OverflowError, ArithmeticError:
                raise ValueError(f"{name}: Expected a valid JSON array.") from None
            values[name] = items
        elif name in ("publication_date", "expiration_date"):
            try:
                if date.fromisoformat(value).isoformat() != value:
                    raise ValueError
            except ValueError:
                raise ValueError(f"{name}: Use YYYY-MM-DD.") from None
            values[name] = value
        else:
            values[name] = unprotect(value)
    return OfferInput.model_validate(values, extra="forbid")


def import_csv(db: Session, user: User, raw: bytes, *, confirm: bool, skip: bool) -> dict[str, Any]:
    headers, rows = parse_file(raw)
    valid = []
    errors = []
    seen = set()
    duplicates = 0
    if confirm:
        begin_batch(db)
    existing = set(db.scalars(select(JobOffer.url).where(JobOffer.user_id == user.id)))
    for number, row in enumerate(rows, 2):
        try:
            offer = parse_row(headers, row)
        except ValidationError as exc:
            reasons = [
                field_error(e) for e in exc.errors(include_input=False, include_context=False)[:8]
            ]
            errors.append({"row": number, "error": " ".join(reasons)})
            continue
        except ValueError as exc:
            errors.append({"row": number, "error": str(exc)})
            continue
        url = str(offer.url)
        if url in existing or url in seen:
            duplicates += 1
            errors.append(
                {
                    "row": number,
                    "error": "URL already exists (including deleted offers)."
                    if url in existing
                    else "Duplicate URL in CSV.",
                }
            )
        else:
            valid.append((number, offer))
        seen.add(url)

    imported = 0
    if confirm and (skip or not errors):
        try:
            for number, offer in valid:
                if skip:
                    try:
                        with db.begin_nested():
                            persist(db, user, offer)
                    except IntegrityError:
                        errors.append({"row": number, "error": "Database constraint conflict."})
                        continue
                else:
                    persist(db, user, offer)
                imported += 1
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "CSV transaction rolled back") from None
    elif confirm:
        db.rollback()
    return {
        "total": len(rows),
        "valid": len(rows) - len(errors),
        "imported": imported,
        "invalid": len(errors) - duplicates,
        "duplicates": duplicates,
        "errors": sorted(errors, key=lambda e: e["row"]),
        "preview": [
            {"row": n, "title": o.title, "company": o.company, "url": str(o.url)}
            for n, o in valid[:20]
        ]
        if not confirm
        else [],
    }
