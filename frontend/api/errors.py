import httpx

from shared.validation import field_error

OVERLAP = "This time overlaps another recruitment event."


def response_error(response: httpx.Response) -> str:
    status = response.status_code
    if status >= 500:
        return "Unexpected server error. Please try again later."
    try:
        body = response.json()
    except ValueError:
        body = None
    detail = body.get("detail") if isinstance(body, dict) else None
    if isinstance(detail, str) and detail in {
        "CSV exceeds 5 MiB",
        "CSV exceeds 1000 data rows",
        "CSV contains no data rows",
        "CSV must be UTF-8",
        "Malformed CSV",
        "CSV requires title, company and url headers",
        "Duplicate CSV headers",
        "Unsupported CSV headers",
        "CSV transaction rolled back",
        "Invalid analytics dates",
        "Invalid selection",
        "Missing bulk value",
    }:
        return detail
    if status == 422:
        if isinstance(detail, list):
            errors = [field_error(item) for item in detail if isinstance(item, dict)]
            if errors:
                return "Validation failed. " + " ".join(errors)
        if detail == "Empty dictionary value":
            return "Validation failed. Enter a nonblank name."
        return "Validation failed. Check the submitted fields."
    if status == 409 and detail == "Schedule overlap":
        return OVERLAP
    if status == 413:
        return "File too large. Maximum attachment size is 10 MiB."
    if status == 404 and detail == "Attachment not found":
        return "Attachment not found. The file may have been removed."
    if status == 409 and detail == "Duplicate offer URL":
        return "Conflict. URL: You already have an offer with this URL."
    if isinstance(detail, str) and detail in {
        "Invalid credentials",
        "Invalid password or confirmation",
        "Cannot change own activation",
        "Offer not found",
        "Event not found",
        "Session not found",
        "User not found",
        "File too large",
    }:
        return detail
    return {
        429: "Too many login attempts. Please wait and try again.",
        401: "Authentication required. Please sign in again.",
        403: "You do not have permission for this action.",
        409: "Conflict. Check for duplicate or incompatible values.",
    }.get(status, "The server rejected the request.")
