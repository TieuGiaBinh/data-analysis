"""Date helpers for the daily TCBS trade-sync job.

The job (``src/main.py``) runs every morning on GitHub Actions at 10:00
Vietnam time (``.github/workflows/main.yml``) and processes the trades of
the previous day. :func:`get_previous_day` builds that date as a string,
which ``src/main.py`` uses both as the Gmail ``subject:`` search keyword and
as the date written to the ``History`` sheet on days without trades.
"""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

# GitHub Actions runs in UTC, so always compute "today" in Vietnam time.
VN_TIMEZONE = ZoneInfo('Asia/Ho_Chi_Minh')


def get_previous_day(date_format: str = '%d/%m/%Y') -> str:
    """Return yesterday's date in Vietnam time as a formatted string.

    "Today" is taken from the current time in ``Asia/Ho_Chi_Minh``, not from
    the machine's clock zone, so the result is the same whether the job runs
    on a UTC GitHub Actions runner or on a local machine. Weekends and
    holidays are not skipped: a run on Monday returns Sunday's date.

    Args:
        date_format: :meth:`datetime.date.strftime` pattern for the result.
            Defaults to ``'%d/%m/%Y'``, the format the TCBS trade-result
            email subjects use, so the string can be used directly as a
            Gmail search keyword.

    Returns:
        The day before the current Vietnam date, formatted with
        ``date_format``, e.g. ``'09/12/2026'`` when run on 10/12/2026.

    Example:
        >>> get_previous_day()  # run on 10/12/2026, Vietnam time
        '09/12/2026'
        >>> get_previous_day('%Y-%m-%d')
        '2026-12-09'
    """
    # Return the day before the day the tool runs, e.g. run on 10/12/2026 -> '09/12/2026'.
    today = datetime.now(VN_TIMEZONE).date()
    # timedelta on a date object handles month/year boundaries
    # (e.g. 01/01/2027 -> '31/12/2026').
    previous_day = today - timedelta(days=1)
    return previous_day.strftime(date_format)
