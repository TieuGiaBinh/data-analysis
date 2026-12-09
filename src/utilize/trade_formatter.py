TEXT_COLUMNS = ['Trade date', 'Settlement date', 'Order type', 'Stock symbol', 'Channel']
NUMBER_COLUMNS = ['Volume', 'Price', 'Value', 'Fee', 'PIT', 'Amount']


def to_number(text: str) -> int:
    # '26,850' -> 26850
    return int(text.replace(',', ''))


def format_trades(data: list) -> list:
    # Convert trade dicts to rows matching the columns of the 'Giao dịch' tab.
    rows = []
    for item in data:
        row = ['=ROW()-1']  # STT: row number minus the header row
        row += [item[column] for column in TEXT_COLUMNS]
        row += [to_number(item[column]) for column in NUMBER_COLUMNS]
        rows.append(row)
    return rows
