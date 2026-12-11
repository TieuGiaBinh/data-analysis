"""Daily job that copies yesterday's TCBS trades from Gmail to Google Sheets.

This is the entry point of the project. It is run once a day by the GitHub
Actions workflow ``.github/workflows/main.yml`` (at 03:16 UTC, i.e. 10:16
Vietnam time) with ``python -m src.main``. For the previous day (Vietnam
time) it:

1. Finds the Gmail messages whose subject contains that date.
2. Downloads every PDF attachment of those messages.
3. Reads the trade table of each PDF and formats it as sheet rows.
4. Appends the rows to the ``Transactions`` tab and writes a status row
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


def main():
    """Copy the previous day's trade confirmations from Gmail to the sheet.

    Builds one set of OAuth credentials shared by the Gmail and Sheets
    clients, searches Gmail for messages whose subject contains yesterday's
    date (``dd/mm/YYYY``, Vietnam time), then for every PDF attachment:
    parses the trade table, appends the formatted rows to the
    ``Transactions`` tab and appends ``[date, 'Yes']`` to the ``History``
    tab.

    Side effects:
        Downloads PDF attachments into the current working directory
        (named ``<gmail_id>_<filename>.pdf``) and appends rows to the
        Google Spreadsheet given by ``SPREAD_SHEET_ID``.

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
    # The trade-result emails carry the trading date in their subject, so the
    # date string is used as a Gmail ``subject:`` search keyword.
    gmail_ids = gmail_service.get_email_ids(f'{previous_day} ')
    logger.info(f'gmail IDs on {previous_day}: {gmail_ids}')
    # Record days without any trade email in the History tab.
    # NOTE: get_email_ids() returns an empty list (never None) when nothing
    if len(gmail_ids) == 0:
        google_sheet.append_data('History', [[previous_day, 'No Transaction']])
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
            google_sheet.append_data('History', [[previous_day, 'Yes']])


if __name__ == '__main__':
    main()
