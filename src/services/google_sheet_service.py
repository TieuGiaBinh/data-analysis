from googleapiclient.discovery import build
from src.utilize.logger import get_log


logger = get_log(__name__)


class GoogleSheetService:
    # Initializes a Google Sheets API client using OAuth 2.0 credentials.
    def __init__(self, credentials, spreadsheet_id: str):
        self.spreadsheet_id = spreadsheet_id
        self.service = build(
            'sheets',
            'v4',
            credentials=credentials,
            cache_discovery=False,
        )

    def append_data(self, sheet_name: str, rows: list) -> int:
        # Append rows after the last row of the sheet.
        # rows is a list of lists: [['1', 'TCB'], ['2', 'FPT']]
        # Returns the number of rows added.
        if not rows:
            logger.info('No data to append')
            return 0

        response = (
            self.service.spreadsheets()
            .values()
            .append(
                spreadsheetId=self.spreadsheet_id,
                range=f"'{sheet_name}'!A1",
                valueInputOption='USER_ENTERED',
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
