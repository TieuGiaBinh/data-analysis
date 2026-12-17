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

    def get_column_values(self, sheet_name: str, column: str = 'A') -> list:
        """Return the displayed values of one column of a sheet.

        Values are read as formatted strings (what the sheet shows), so a
        date cell comes back like ``'09/12/2026'`` when the column uses the
        ``dd/mm/yyyy`` format.

        Args:
            sheet_name: Name of the tab, e.g. ``'History'``.
            column: Column letter to read. Defaults to ``'A'``.

        Returns:
            A list of strings, one per row from row 1 down to the last
            non-empty cell of the column (header included). Empty cells in
            between come back as ``''``. Empty list if the column is empty.

        Raises:
            googleapiclient.errors.HttpError: If the request fails, e.g. the
                tab does not exist or the credentials lack the Sheets scope.

        Example:
            >>> sheet.get_column_values('History')
            ['Date', '09/12/2026', '10/12/2026']
        """
        response = (
            self.service.spreadsheets()
            .values()
            .get(
                spreadsheetId=self.spreadsheet_id,
                range=f"'{sheet_name}'!{column}:{column}",
                majorDimension='COLUMNS',
            )
            .execute()
        )

        # With majorDimension=COLUMNS the API returns [[cell1, cell2, ...]];
        # the 'values' key is missing entirely when the column is empty.
        columns = response.get('values', [])
        return columns[0] if columns else []
