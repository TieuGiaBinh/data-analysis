"""Daily job that copies yesterday's TCBS trades from Gmail to Google Sheets.

This is the entry point of the project. It is run once a day by the GitHub
Actions workflow ``.github/workflows/main.yml`` (at 03:16 UTC, i.e. 10:16
Vietnam time) with ``python -m src.main``. For the previous day (Vietnam
time) it:

1. Checks the ``Date`` column (column A) of the ``History`` tab. If the date
   is already there (``Yes``, ``No Transaction`` or ``Manual update``), the
   day was already processed and the job stops without changing anything.
   This makes re-runs (e.g. a manual ``workflow_dispatch``) safe: trades are
   never appended twice.
2. Finds the Gmail messages whose subject contains that date.
3. Downloads every PDF attachment of those messages.
4. Reads the trade table of each PDF and formats it as sheet rows.
5. Appends the rows to the ``Transactions`` tab and writes a status row
   (date + ``Yes`` / ``No Transaction``) to the ``History`` tab.

Required environment variables (stored as GitHub Actions secrets):
    GMAIL_CLIENT_ID: OAuth client ID from Google Cloud Console.
    GMAIL_CLIENT_SECRET: OAuth client secret from Google Cloud Console.
    GMAIL_REFRESH_TOKEN: Refresh token issued with the Gmail read-only and
        Sheets scopes (see ``src/services/google_auth.py``).
    SPREAD_SHEET_ID: ID of the target Google Spreadsheet.
"""
import os
from src.utilize.logger import get_log
from src.services.gmail_service import GmailService
from src.services.pdf_reader import PdfReader
from src.services.google_auth import build_credentials
from src.services.google_sheet_service import GoogleSheetService
from src.utilize.trade_formatter import format_trades
from src.utilize.date_helper import get_previous_day


logger = get_log(__name__)

# Tab that keeps one status row per processed day; column A holds the date.
HISTORY_SHEET = 'History'


def is_already_updated(google_sheet: GoogleSheetService, day: str) -> bool:
    """Check whether a day already has a status row in the History tab.

    Compares ``day`` with every displayed value of column A of the
    ``History`` tab. Any row with that date counts, whatever its status
    (``Yes``, ``No Transaction`` or ``Manual update``).

    Args:
        google_sheet: Sheets client for the target spreadsheet.
        day: Date to look for, in the same format the column displays,
            e.g. ``'09/12/2026'`` (``dd/mm/YYYY``).

    Returns:
        True if ``day`` is found in column A, otherwise False.

    Raises:
        googleapiclient.errors.HttpError: If the History tab cannot be read.

    Example:
        >>> is_already_updated(google_sheet, '09/12/2026')
        True
    """
    # Values are read as displayed text, so the column must keep the
    # dd/mm/yyyy format; strip() ignores stray spaces typed by hand.
    dates = google_sheet.get_column_values(HISTORY_SHEET, 'A')
    return day in (value.strip() for value in dates)


def main():
    """Copy the previous day's trade confirmations from Gmail to the sheet.

    Builds one set of OAuth credentials shared by the Gmail and Sheets
    clients and computes yesterday's date (``dd/mm/YYYY``, Vietnam time).
    If that date is already in column A of the ``History`` tab, logs a
    message and returns without touching Gmail or the sheet. Otherwise it
    searches Gmail for messages whose subject contains the date, then for
    every PDF attachment: parses the trade table, appends the formatted rows
    to the ``Transactions`` tab and appends ``[date, 'Yes']`` to the
    ``History`` tab. If no message is found, appends
    ``[date, 'No Transaction']`` to ``History`` instead.

    Side effects:
        Downloads PDF attachments into the current working directory
        (named ``<gmail_id>_<filename>.pdf``) and appends rows to the
        Google Spreadsheet given by ``SPREAD_SHEET_ID``. Nothing is
        downloaded or written when the day is already in ``History``.

    Raises:
        KeyError: If one of the required environment variables is not set.
        google.auth.exceptions.RefreshError: If the refresh token or client
            secret is invalid or revoked.
        googleapiclient.errors.HttpError: If a Gmail or Sheets API request
            fails (e.g. missing scope, wrong spreadsheet ID or tab name).
        FileNotFoundError: If a downloaded PDF cannot be found on disk.
    """
    logger.info('Data analysis project')
    # One credentials object serves both Gmail and Sheets; the refresh token
    # must therefore carry both scopes (see google_auth.SCOPES).
    credentials = build_credentials(os.environ['GMAIL_CLIENT_ID'], os.environ['GMAIL_CLIENT_SECRET'], os.environ['GMAIL_REFRESH_TOKEN'])
    gmail_service = GmailService(credentials)
    google_sheet = GoogleSheetService(credentials, os.environ['SPREAD_SHEET_ID'])
    # The job runs the morning after the trading day, so it always processes
    # "yesterday" in Vietnam time (format dd/mm/YYYY, e.g. '09/12/2026').
    previous_day = get_previous_day()

    # Stop early if this day was already processed (by an earlier run or by
    # hand), so re-running the job never appends the same trades twice.
    if is_already_updated(google_sheet, previous_day):
        logger.info(f'{previous_day} is already in {HISTORY_SHEET}, data was updated before. Stop.')
        return

    # The trade-result emails carry the trading date in their subject, so the
    # date string is used as a Gmail ``subject:`` search keyword.
    gmail_ids = gmail_service.get_email_ids(f'{previous_day} ')
    logger.info(f'gmail IDs on {previous_day}: {gmail_ids}')
    # Record days without any trade email in the History tab.
    # NOTE: get_email_ids() returns an empty list (never None) when nothing
    if len(gmail_ids) == 0:
        google_sheet.append_data(HISTORY_SHEET, [[previous_day, 'No Transaction']])
    for gmail_id in gmail_ids:
        # Saves each PDF attachment to disk and returns the file paths.
        path_files = gmail_service.get_attachment(gmail_id)
        for path_file in path_files:
            pdf_reader = PdfReader(path_file)
            # List of dicts keyed by English column names, e.g. 'Trade date'.
            pdf_data = pdf_reader.read_data()
            # Rows in the column order of the Transactions tab, with numbers
            # converted from '26,850' strings to ints.
            appending_data = format_trades(pdf_data)
            google_sheet.append_data('Transactions', appending_data)
            # One 'Yes' status row is written per PDF file processed.
            google_sheet.append_data(HISTORY_SHEET, [[previous_day, 'Yes']])


if __name__ == '__main__':
    main()
