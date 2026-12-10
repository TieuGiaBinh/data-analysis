from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

# GitHub Actions runs in UTC, so always compute "today" in Vietnam time.
VN_TIMEZONE = ZoneInfo('Asia/Ho_Chi_Minh')


def get_previous_day(date_format: str = '%d/%m/%Y') -> str:
    # Return the day before the day the tool runs, e.g. run on 10/12/2026 -> '09/12/2026'.
    today = datetime.now(VN_TIMEZONE).date()
    previous_day = today - timedelta(days=1)
    return previous_day.strftime(date_format)
