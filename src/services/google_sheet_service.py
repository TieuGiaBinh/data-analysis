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
