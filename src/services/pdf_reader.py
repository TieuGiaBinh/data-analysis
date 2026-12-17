"""Read the trade table from a TCBS trade-result PDF.

``src/main.py`` downloads the PDF attachment of each TCBS trade-result email
(see ``GmailService.get_attachment``) and passes its path to
:class:`PdfReader`. :meth:`PdfReader.read_data` extracts the trade table with
``pdfplumber`` and returns one dict per trade, keyed by the English part of
the bilingual column headers (e.g. ``'Ngày giao dịch (Trade date)'`` becomes
``'Trade date'``). ``src/utilize/trade_formatter.py`` then turns those dicts
into rows for the ``Transactions`` tab of the Google Sheet.

Attributes:
    ENGLISH_NAME_PATTERN: Regex that captures the text inside the last pair
        of round brackets at the end of a header cell.
"""
import re
from pathlib import Path

import pdfplumber

from src.utilize.logger import get_log


logger = get_log(__name__)

# English text inside the last pair of brackets: 'Ngày giao dịch (Trade date)' -> 'Trade date'
# The match must be at the end of the cell (only whitespace after ')'), and the
# captured text cannot contain brackets itself.
ENGLISH_NAME_PATTERN = re.compile(r'\(([^()]*)\)\s*$')


class PdfReader:
    """Read the trade table of a TCBS PDF and return its rows as dicts.

    The table may span several pages; header rows are detected by their
    first cell (``'STT (No)'``) and reused for continuation pages that have
    no header. Tables seen before the first header (e.g. account info boxes)
    are ignored, and the ``'Tổng cộng'`` (total) row is skipped.

    Args:
        file_path: Path of the PDF file on disk.

    Attributes:
        file_path: Path of the PDF file that :meth:`read_data` opens.

    Raises:
        FileNotFoundError: If ``file_path`` does not point to an existing file.
    """

    def __init__(self, file_path: Path):
        self.file_path = file_path

        # Fail early with a clear message instead of a pdfplumber error later.
        if not self.file_path.is_file():
            raise FileNotFoundError(f'PDF file not found: {self.file_path}')

    def read_data(self) -> list:
        """Return every trade row of the PDF as a dict.

        Opens the PDF, walks through all tables on all pages and maps each
        data row to the most recent header row. Cell text is normalized by
        :meth:`_clean_row` (``None`` becomes ``''``, line breaks and repeated
        spaces become single spaces). All values stay strings; number
        conversion is done later by ``trade_formatter``. Logs the number of
        rows read at INFO level.

        Returns:
            A list of dicts, one per trade, in PDF order. Each dict maps an
            English column name to its cell text, e.g.
            ``{'No': '1', 'Trade date': '23/11/2026', 'Order type':
            'Mua(Buy)', ...}``. Empty list if no header row is found.

        Raises:
            pdfminer.pdfparser.PDFSyntaxError: If the file is not a valid PDF
                (raised by ``pdfplumber.open``).
        """
        data = []
        # Kept across pages and tables so continuation tables reuse it.
        header = None

        with pdfplumber.open(self.file_path) as pdf:
            for page in pdf.pages:
                for table in page.extract_tables():
                    rows = [self._clean_row(row) for row in table]

                    # A table that continues on the next page may have no header,
                    # so the header of the previous page is reused.
                    if rows and self._is_header_row(rows[0]):
                        header = [self._english_name(cell) for cell in rows[0]]
                        rows = rows[1:]

                    if header is None:
                        # No header seen yet: this is not the trade table.
                        continue

                    for row in rows:
                        # Skip empty rows and the 'Tổng cộng' (total) row.
                        # zip() silently drops extra cells if a row is longer
                        # than the header (and missing keys if it is shorter).
                        if any(row) and not self._is_total_row(row):
                            data.append(dict(zip(header, row)))

        logger.info(f'{self.file_path.name}: {len(data)} rows read')
        return data

    @staticmethod
    def _clean_row(row: list) -> list:
        r"""Normalize the cells of one table row to single-line strings.

        Args:
            row: Raw row from ``page.extract_tables()``; cells are strings
                or ``None``.

        Returns:
            A list of the same length where ``None`` becomes ``''`` and all
            runs of whitespace (including ``'\n'``) become one space, with
            leading and trailing spaces removed.

        Example:
            >>> PdfReader._clean_row(['Ngày giao dịch\n(Trade date)', None])
            ['Ngày giao dịch (Trade date)', '']
        """
        # pdfplumber returns None for empty cells and '\n' inside wrapped text:
        # 'Ngày giao dịch\n(Trade date)' -> 'Ngày giao dịch (Trade date)'
        return [' '.join((cell or '').split()) for cell in row]

    @staticmethod
    def _is_header_row(row: list) -> bool:
        """Check whether a cleaned row is the header of the trade table.

        Args:
            row: Row already cleaned by :meth:`_clean_row`.

        Returns:
            True if the row is not empty and its first cell starts with
            ``'STT'``, otherwise False.
        """
        # The header row of the TCBS table always starts with 'STT (No)'.
        return bool(row) and row[0].startswith('STT')

    @staticmethod
    def _is_total_row(row: list) -> bool:
        """Check whether a cleaned row is the total row of the table.

        Args:
            row: Row already cleaned by :meth:`_clean_row`.

        Returns:
            True if the row is not empty and its first cell starts with
            ``'Tổng cộng'``, otherwise False.
        """
        # The last row of the table: ['Tổng cộng', '', ..., '80,424']
        return bool(row) and row[0].startswith('Tổng cộng')

    @staticmethod
    def _english_name(header_cell: str) -> str:
        """Extract the English column name from a bilingual header cell.

        Args:
            header_cell: Cleaned header text, e.g.
                ``'Ngày giao dịch (Trade date)'``.

        Returns:
            The stripped text inside the last pair of brackets at the end of
            the cell, or ``header_cell`` unchanged if there is none.

        Example:
            >>> PdfReader._english_name('Ngày giao dịch (Trade date)')
            'Trade date'
        """
        # Keep only the English name in brackets; keep the cell as it is if there is none.
        # 'Ngày giao dịch (Trade date)' -> 'Trade date'
        match = ENGLISH_NAME_PATTERN.search(header_cell)
        return match.group(1).strip() if match else header_cell
