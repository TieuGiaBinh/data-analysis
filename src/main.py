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
    logger.info('Data analysis project')
    credentials = build_credentials(os.environ['GMAIL_CLIENT_ID'], os.environ['GMAIL_CLIENT_SECRET'], os.environ['GMAIL_REFRESH_TOKEN'])
    gmail_service = GmailService(credentials)
    google_sheet = GoogleSheetService(credentials, os.environ['SPREAD_SHEET_ID'])
    previous_day = get_previous_day()
    gmail_ids = gmail_service.get_email_ids(f'{previous_day} ')
    logger.info(f'gmail IDs on {previous_day}: {gmail_ids}')
    if gmail_ids is None:
        google_sheet.append_data('History', [previous_day, 'No Transaction'])
    for gmail_id in gmail_ids:
        path_files = gmail_service.get_attachment(gmail_id)
        logger.info(f'path_files: {path_files}')
        for path_file in path_files:
            pdf_reader = PdfReader(path_file)
            pdf_data = pdf_reader.read_data()
            appending_data = format_trades(pdf_data)
            google_sheet.append_data('Transactions', appending_data)
            google_sheet.append_data('History', [previous_day, 'Yes'])


if __name__ == '__main__':
    main()
