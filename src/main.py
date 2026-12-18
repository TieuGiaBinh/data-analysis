"""Daily job that copies yesterday's TCBS trades from Gmail to Google Sheets.

This is the entry point of the project. It is run twice a day by the GitHub
Actions workflow ``.github/workflows/main.yml`` (at 02:16 and 11:16 Vietnam
time, i.e. 19:16 and 04:16 UTC) with ``python -m src.main``. Both runs
process the same day; the second one only does work if the first one did
not record that day in ``History`` (see step 1). For the previous day
(Vietnam time) it:

1. Reads the ``History`` tab (column A ``Date``, column B status). If the
   date already has a ``Yes`` or ``Manual update`` row, the day's trades
   are in the sheet and the job stops without changing anything, so a
   second run (or a manual ``workflow_dispatch``) never appends trades
   twice. A ``No Transaction`` row does NOT stop the job: the trade email
   may simply have arrived after the 02:16 run, so the 11:16 run searches
   Gmail again.
2. Finds the Gmail messages whose subject contains that date.
3. Downloads every PDF attachment of those messages.
4. Reads the trade table of each PDF and formats it as sheet rows.
5. Appends the rows to the ``Transactions`` tab and writes a status row
   (date + ``Yes``) to the ``History`` tab. If no email is found, writes
   (date + ``No Transaction``) instead, or (date + ``Weekend``) when the
   day is a Saturday or Sunday, unless such a row already exists.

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
from src.utilize.date_helper import get_previous_day, is_weekend


logger = get_log(__name__)

# Tab that keeps one status row per processed day; column A holds the date,
# column B the status.
HISTORY_SHEET = 'History'
# Statuses meaning the day's trades are already in the Transactions tab.
DONE_STATUSES = {'Yes', 'Manual update'}
NO_TRANSACTION = 'No Transaction'
# Written instead of NO_TRANSACTION on Saturdays and Sundays (market closed).
WEEKEND = 'Weekend'


def get_history_statuses(google_sheet: GoogleSheetService, day: str) -> set:
    """Return the statuses already recorded for a day in the History tab.

    Reads columns A (date) and B (status) of the ``History`` tab and
    collects column B of every row whose date equals ``day``.

    Args:
        google_sheet: Sheets client for the target spreadsheet.
        day: Date to look for, in the same format the column displays,
            e.g. ``'09/12/2026'`` (``dd/mm/YYYY``).

    Returns:
        The set of statuses found for ``day``, e.g. ``{'No Transaction'}``
        or ``{'No Transaction', 'Yes'}``. A row with a date but no status
        adds ``''``. Empty set if the day is not in the tab.

    Raises:
        googleapiclient.errors.HttpError: If the History tab cannot be read.

    Example:
        >>> get_history_statuses(google_sheet, '12/12/2026')
        {'No Transaction'}
    """
    statuses = set()
    for row in google_sheet.get_rows(HISTORY_SHEET, 'A:B'):
        # Values are read as displayed text, so column A must keep the
        # dd/mm/yyyy format; strip() ignores stray spaces typed by hand.
        # The API drops trailing empty cells, so a row may have 0 or 1 cells.
        if row and row[0].strip() == day:
            statuses.add(row[1].strip() if len(row) > 1 else '')
    return statuses


def main():
    """Copy the previous day's trade confirmations from Gmail to the sheet.

    Builds one set of OAuth credentials shared by the Gmail and Sheets
    clients and computes yesterday's date (``dd/mm/YYYY``, Vietnam time).
    If the ``History`` tab already has a ``Yes`` or ``Manual update`` row
    for that date, logs a message and returns without touching Gmail or the
    sheet. Otherwise it searches Gmail for messages whose subject contains
    the date, then for every PDF attachment: parses the trade table, appends
    the formatted rows to the ``Transactions`` tab and appends
    ``[date, 'Yes']`` to the ``History`` tab. If no message is found, appends
    ``[date, 'No Transaction']`` to ``History`` (``[date, 'Weekend']`` for a
    Saturday or Sunday), but only when the day does not have such a row yet
    (the 02:16 run may have written it already).

    Side effects:
        Downloads PDF attachments into the current working directory
        (named ``<gmail_id>_<filename>.pdf``) and appends rows to the
        Google Spreadsheet given by ``SPREAD_SHEET_ID``. Nothing is
        downloaded or written when the day already has a ``Yes`` or
        ``Manual update`` row in ``History``. An earlier ``No Transaction``
        row is left in place when trades are found later.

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

    # Stop early if this day's trades are already in the sheet (written by an
    # earlier run or by hand), so re-running never appends them twice.
    # 'No Transaction' does not stop the job: the email may come in late.
    statuses = get_history_statuses(google_sheet, previous_day)
    if statuses & DONE_STATUSES:
        logger.info(f'{previous_day} is already in {HISTORY_SHEET} ({", ".join(sorted(statuses))}), data was updated before. Stop.')
        return

    # The trade-result emails carry the trading date in their subject, so the
    # date string is used as a Gmail ``subject:`` search keyword.
    gmail_ids = gmail_service.get_email_ids(f'{previous_day} ')
    logger.info(f'gmail IDs on {previous_day}: {gmail_ids}')
    # Record days without any trade email in the History tab.
    # NOTE: get_email_ids() returns an empty list (never None) when nothing
    if len(gmail_ids) == 0:
        # The market is closed on Saturday and Sunday, so label those days
        # 'Weekend' instead of 'No Transaction'.
        status = WEEKEND if is_weekend(previous_day) else NO_TRANSACTION
        # Write the status only once per day, even if both runs find no email.
        if statuses & {NO_TRANSACTION, WEEKEND}:
            logger.info(f'{previous_day} already marked {", ".join(sorted(statuses))}, nothing to write')
        else:
            google_sheet.append_data(HISTORY_SHEET, [[previous_day, status]])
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
