"""Convert parsed TCBS trade rows into rows for the Google Sheet.

``PdfReader.read_data()`` returns each trade as a dict of strings keyed by
the English column names of the TCBS trade-result PDF (e.g. ``'Trade date'``,
``'Volume'``). This module turns those dicts into lists ordered like the
columns of the ``Transactions`` tab, with numeric columns converted from
thousands-separated strings (``'26,850'``) to ``int``. ``src/main.py`` then
appends the rows with ``GoogleSheetService.append_data``.

Attributes:
    TEXT_COLUMNS: PDF columns copied to the sheet unchanged, in sheet order.
    NUMBER_COLUMNS: PDF columns converted to ``int``, in sheet order. They
        follow the text columns in each row.
"""
# Column order here must match the column order of the Transactions tab
# (after the leading STT column). Names are the English labels that
# PdfReader extracts from the bilingual PDF headers.
TEXT_COLUMNS = ['Trade date', 'Settlement date', 'Order type', 'Stock symbol', 'Channel']
# 'PIT' is the personal income tax withheld on the trade.
NUMBER_COLUMNS = ['Volume', 'Price', 'Value', 'Fee', 'PIT', 'Amount']


def to_number(text: str) -> int:
    """Convert a thousands-separated number string to an integer.

    Args:
        text: Number as printed in the TCBS PDF, using commas as thousands
            separators and no decimal part.

    Returns:
        The integer value of ``text``.

    Raises:
        ValueError: If ``text`` is empty or is not a whole number after the
            commas are removed (e.g. ``'12.5'`` or ``'-'``).

    Example:
        >>> to_number('26,850')
        26850
    """
    # '26,850' -> 26850
    return int(text.replace(',', ''))


def format_trades(data: list) -> list:
    """Build Transactions-tab rows from parsed trade dicts.

    Each output row is: an STT formula, the ``TEXT_COLUMNS`` values as
    strings, then the ``NUMBER_COLUMNS`` values as ints.

    Args:
        data: Trade rows from ``PdfReader.read_data()``; each dict maps an
            English column name to its cell text and must contain every key
            in ``TEXT_COLUMNS`` and ``NUMBER_COLUMNS``. Extra keys (e.g.
            ``'No'``) are ignored.

    Returns:
        A list of rows (lists), one per trade, in the same order as
        ``data``. Empty list if ``data`` is empty.

    Raises:
        KeyError: If a trade dict is missing one of the expected columns,
            e.g. when the PDF layout or header text changes.
        ValueError: If a numeric cell cannot be converted by ``to_number``.

    Example:
        >>> format_trades([{'Trade date': '23/11/2026',
        ...                 'Settlement date': '25/11/2026',
        ...                 'Order type': 'Mua(Buy)', 'Stock symbol': 'TCB',
        ...                 'Channel': 'Online', 'Volume': '100',
        ...                 'Price': '26,850', 'Value': '2,685,000',
        ...                 'Fee': '2,685', 'PIT': '0', 'Amount': '2,687,685'}])
        [['=ROW()-1', '23/11/2026', '25/11/2026', 'Mua(Buy)', 'TCB', 'Online', 100, 26850, 2685000, 2685, 0, 2687685]]
    """
    # Convert trade dicts to rows matching the columns of the Transactions tab.
    rows = []
    for item in data:
        # STT: row number minus the header row. The formula is evaluated by
        # Sheets because append_data uses valueInputOption='USER_ENTERED', so
        # numbering stays correct wherever the row is appended.
        row = ['=ROW()-1']
        row += [item[column] for column in TEXT_COLUMNS]
        row += [to_number(item[column]) for column in NUMBER_COLUMNS]
        rows.append(row)
    return rows
