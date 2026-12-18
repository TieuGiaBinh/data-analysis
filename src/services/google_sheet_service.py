"""Google Sheets client used by the daily TCBS trade job.

Wraps the Google Sheets API v4 ``spreadsheets.values`` endpoints behind
:class:`GoogleSheetService`, which is bound to a single spreadsheet.
``src/main.py`` uses it to read the ``History`` tab (to skip days that were
already processed), append trade rows to the ``Transactions`` tab and append
a status row to ``History``.

This module reads no environment variables. The caller passes in the
credentials built by ``src/services/google_auth.py`` and the spreadsheet ID
(the ``SPREAD_SHEET_ID`` secret).
"""
from googleapiclient.discovery import build
from src.utilize.logger import get_log


logger = get_log(__name__)


class GoogleSheetService:
    """Read and append rows in one Google Spreadsheet.

    The tab name is passed to each method, so one instance can work with
    every tab of the spreadsheet.

    Args:
        credentials (google.oauth2.credentials.Credentials): OAuth 2.0
            credentials carrying the ``spreadsheets`` scope, normally from
            ``build_credentials()``.
        spreadsheet_id: ID of the target spreadsheet, i.e. the part between
            ``/d/`` and ``/edit`` in its URL.

    Attributes:
        spreadsheet_id (str): ID of the spreadsheet used by every request.
        service (googleapiclient.discovery.Resource): Sheets API v4 client.

    Example:
        >>> sheet = GoogleSheetService(credentials, spreadsheet_id)
        >>> sheet.append_data('History', [['09/12/2026', 'Yes']])
        1
    """

    def __init__(self, credentials, spreadsheet_id: str):
        self.spreadsheet_id = spreadsheet_id
        self.service = build(
            'sheets',
            'v4',
            credentials=credentials,
            # The discovery file cache does not work with google-auth
            # credentials and would only log a warning.
            cache_discovery=False,
        )

    def append_data(self, sheet_name: str, rows: list) -> int:
        """Append rows below the existing table of a sheet.

        New rows are inserted after the table that starts at ``A1``, so
        existing data is never overwritten. Values are parsed as if typed
        into the Sheets UI: formulas such as ``'=ROW()-1'`` are evaluated,
        and date or number strings are converted using the spreadsheet's
        locale.

        Args:
            sheet_name: Name of the tab, e.g. ``'Transactions'``.
            rows: Rows to add, each one a list of cell values in column
                order starting at column A, e.g.
                ``[['1', 'TCB'], ['2', 'FPT']]``.

        Returns:
            The number of rows added, as reported by the API. ``0`` if
            ``rows`` is empty, in which case no request is sent.

        Raises:
            googleapiclient.errors.HttpError: If the request fails, e.g. the
                tab does not exist or the credentials lack the Sheets scope.

        Example:
            >>> sheet.append_data('History', [['09/12/2026', 'Yes']])
            1
        """
        if not rows:
            logger.info('No data to append')
            return 0

        response = (
            self.service.spreadsheets()
            .values()
            .append(
                spreadsheetId=self.spreadsheet_id,
                # A1 is not the write position: the API uses it to locate the
                # table, then appends after that table's last row. The quotes
                # allow tab names that contain spaces.
                range=f"'{sheet_name}'!A1",
                # Needed so the STT formula '=ROW()-1' built by
                # format_trades() is evaluated instead of stored as text.
                valueInputOption='USER_ENTERED',
                # Insert new rows rather than writing over cells that may
                # already hold data below the table.
                insertDataOption='INSERT_ROWS',
                body={'values': rows},
            )
            .execute()
        )

        added = response.get('updates', {}).get('updatedRows', 0)
        logger.info(f'{added} rows appended to {sheet_name}')
        return added

    def get_rows(self, sheet_name: str, columns: str = 'A:B') -> list:
        """Return the displayed values of some columns of a sheet, row by row.

        Values are read as formatted strings (what the sheet shows), so a
        date cell comes back like ``'09/12/2026'`` when the column uses the
        ``dd/mm/yyyy`` format.

        Args:
            sheet_name: Name of the tab, e.g. ``'History'``.
            columns: Column range in A1 notation, without row numbers.
                Defaults to ``'A:B'``.

        Returns:
            A list of rows (lists of strings) from row 1 down to the last
            non-empty row, header included. Trailing empty cells of a row
            are left out by the API, so rows can be shorter than the range
            (an empty row is ``[]``). Empty list if the range is empty.

        Raises:
            googleapiclient.errors.HttpError: If the request fails, e.g. the
                tab does not exist or the credentials lack the Sheets scope.

        Example:
            >>> sheet.get_rows('History')
            [['Date', 'Update data'], ['09/12/2026', 'Yes']]
        """
        response = (
            self.service.spreadsheets()
            .values()
            .get(
                spreadsheetId=self.spreadsheet_id,
                range=f"'{sheet_name}'!{columns}",
            )
            .execute()
        )

        # The 'values' key is missing entirely when the range is empty.
        return response.get('values', [])
