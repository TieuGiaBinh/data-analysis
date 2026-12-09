import os
from src.utilize.logger import get_log
from src.services.gmail_service import GmailService
from src.services.pdf_reader import PdfReader
from src.services.google_auth import build_credentials
# from src.services.google_sheet_service import GoogleSheetService


logger = get_log(__name__)


def main():
    logger.info('Data analysis project')
    credentials = build_credentials(os.environ['GMAIL_CLIENT_ID'], os.environ['GMAIL_CLIENT_SECRET'], os.environ['GMAIL_REFRESH_TOKEN'])
    gmail_service = GmailService(credentials)
    # google_sheet = GoogleSheetService(credentials, os.environ['SPREAD_SHEET_ID'])
    gmail_ids = gmail_service.get_email_ids('04/12/2026 ')
    logger.info(f'gmail IDs: {gmail_ids}')
    data = []
    for gmail_id in gmail_ids:
        path_files = gmail_service.get_attachment(gmail_id)
        logger.info(f'path_files: {path_files}')
        for path_file in path_files:
            pdf_reader = PdfReader(path_file)
            logger.info(f'pdf reader: {pdf_reader}')
            data.append(pdf_reader.read_data())

    logger.info(f'attachments data: {data}')


if __name__ == '__main__':
    main()
