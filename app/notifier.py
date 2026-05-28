from datetime import date
import httpx

from .config import DISCORD_WEBHOOK_URL

STATUS_COLORS = {
    "valid": 0x2ECC71,
    "expiring_soon": 0xF1C40F,
    "expired": 0xE74C3C,
    "unknown": 0x95A5A6,
    "error": 0x992D22,
}


def _fmt_date(d: date | None) -> str:
    return d.isoformat() if d else "—"


async def send_scan_result(
    *,
    filename: str,
    original_filename: str | None,
    category: str | None,
    issue_date: date | None,
    expiry_date: date | None,
    status: str,
    days_until_expiry: int | None,
    error: str | None = None,
) -> None:
    if not DISCORD_WEBHOOK_URL:
        return

    title = f"📄 {category or 'Unknown'} — {original_filename or filename}"
    if error:
        description = f"**OCR error:** {error}"
    elif days_until_expiry is None:
        description = "Scan complete"
    elif days_until_expiry < 0:
        description = f"⚠️ Expired {abs(days_until_expiry)} day(s) ago"
    elif days_until_expiry == 0:
        description = "⚠️ Expires today"
    else:
        description = f"Expires in {days_until_expiry} day(s)"

    embed = {
        "title": title,
        "description": description,
        "color": STATUS_COLORS.get(status, STATUS_COLORS["unknown"]),
        "fields": [
            {"name": "Category", "value": category or "Unknown", "inline": True},
            {"name": "Status", "value": status.replace("_", " ").title(), "inline": True},
            {"name": "Saved as", "value": f"`{filename}`", "inline": False},
            {"name": "Issue date", "value": _fmt_date(issue_date), "inline": True},
            {"name": "Expiry date", "value": _fmt_date(expiry_date), "inline": True},
        ],
    }

    async with httpx.AsyncClient(timeout=10) as client:
        try:
            await client.post(DISCORD_WEBHOOK_URL, json={"embeds": [embed]})
        except httpx.HTTPError:
            pass
