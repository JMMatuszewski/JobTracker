from typing import Any

# Only display known field names and fixed messages. FastAPI input, ctx and
# even validator messages can contain submitted credentials.
FIELDS = set(
    [
        "title",
        "company",
        "url",
        "client_company",
        "company_type",
        "location",
        "address",
        "description",
        "source",
        "publication_date",
        "expiration_date",
        "english",
        "experience_years",
        "recruitment_mode",
        "attractiveness",
        "chance",
        "notes",
        "availability",
        "status",
        "categories",
        "seniorities",
        "work_arrangements",
        "employment_types",
        "required_technologies",
        "optional_technologies",
        "contracts",
        "kind",
        "minimum",
        "maximum",
        "currency",
        "basis",
        "period",
        "offer_id",
        "start",
        "end",
        "mode",
        "meeting_url",
        "contact_person",
        "email",
        "phone",
        "preparation",
        "feedback",
        "username",
        "password",
        "confirmation",
        "current_password",
        "remember_me",
        "name",
        "active",
        "offset",
        "limit",
        "q",
        "deleted",
    ]
)

RULES = {
    "Title and company required": "Title and company are required.",
    "Client must differ from company": "Client company must differ from company.",
    "Invalid dates": "Expiration date must be on or after publication date.",
    "Duplicate contract": "Choose each contract type only once.",
    "Technology overlap": "Required and optional technologies must differ.",
    "Minimum exceeds maximum": "Minimum must not exceed maximum.",
    "End precedes start": "End must be on or after start.",
    "Empty list item": "Remove empty list items.",
    "Passwords differ": "Password and confirmation must match.",
}

MESSAGES = {
    "extra_forbidden": "Unsupported field.",
    "missing": "Required.",
    "string_too_short": "Enter a longer value.",
    "string_too_long": "Enter a shorter value.",
    "string_pattern_mismatch": "Use letters, numbers, dots, underscores or hyphens.",
    "literal_error": "Select an available option.",
    "greater_than_equal": "Value is too low.",
    "less_than_equal": "Value is too high.",
    "int_parsing": "Enter a whole number.",
    "decimal_max_places": "Use at most two decimal places.",
    "timezone_aware": "Include a time zone offset.",
}


def field_error(item: dict[str, Any]) -> str:
    loc = item.get("loc")
    parts = []
    for key in loc if isinstance(loc, (tuple, list)) else []:
        if isinstance(key, str) and key in FIELDS:
            parts.append(key.replace("_", " ").capitalize().replace("Url", "URL"))
        elif isinstance(key, int) and parts:
            parts[-1] += f" {key + 1}"
    field = " / ".join(parts)
    code = str(item.get("type"))
    rule = str(item.get("msg")).removeprefix("Value error, ")
    if rule in RULES:
        message = RULES[rule]
    elif code.startswith("url") or field in ("URL", "Meeting url"):
        message = "Enter a valid HTTP or HTTPS URL."
    elif code.startswith("datetime"):
        message = "Enter an ISO date and time with a time zone offset."
    elif code.startswith("date"):
        message = "Enter a valid date (YYYY-MM-DD)."
    elif field == "Email":
        message = "Enter a valid email address."
    elif code == "string_too_short" and field in ("Title", "Company"):
        message = "Required."
    elif code.startswith("decimal") and code not in MESSAGES:
        message = "Enter a valid decimal number."
    else:
        message = MESSAGES.get(code, "Invalid value.")
    return f"{field}: {message}" if field else message
