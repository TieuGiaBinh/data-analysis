"""Shared logger factory for the data-analysis project.

Every module in ``src`` gets its logger through :func:`get_log` instead of
calling :mod:`logging` directly, e.g. ``logger = get_log(__name__)`` at the
top of ``src/main.py`` and the services in ``src/services``. This keeps the
output format the same across the whole daily job, so the GitHub Actions
log (``.github/workflows/main.yml``) is easy to read.

Each line is printed as ``<logger name> | <LEVEL> | <message>``, for example
``src.services.google_sheet_service | INFO | 3 rows appended to Transactions``.
"""
import logging


def get_log(name: str) -> logging.Logger:
    """Return an INFO-level console logger for the given module name.

    The logger writes to a stream handler (``sys.stderr`` by default) with
    the format ``%(name)s | %(levelname)s | %(message)s``. Calling this
    function several times with the same name returns the same logger and
    does not attach a second handler, so messages are never printed twice.

    Args:
        name: Logger name, normally the caller's ``__name__``
            (e.g. ``"src.services.gmail_service"``). It is shown as the
            first field of every log line.

    Returns:
        The :class:`logging.Logger` registered under ``name``, with its level
        set to ``logging.INFO`` and one console handler attached.

    Example:
        >>> logger = get_log(__name__)
        >>> logger.info('Data analysis project')
        __main__ | INFO | Data analysis project
    """
    logger = logging.getLogger(name)
    # INFO so the job's progress messages (rows read, rows appended, Gmail
    # IDs found) appear in the GitHub Actions log; DEBUG is filtered out.
    logger.setLevel(logging.INFO)

    # Use a consistent format for log output to make messages easier to read.
    # No timestamp field: GitHub Actions already timestamps every log line.
    log_format = logging.Formatter(fmt='%(name)s | %(levelname)s | %(message)s')

    # Attach a console handler so logs are emitted to the terminal.
    # StreamHandler() with no argument writes to sys.stderr.
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(log_format)

    # Avoid adding duplicate handlers when the same logger is reused.
    # logging.getLogger() returns the same object for the same name, so a
    # second call would otherwise print every message twice. The handler
    # created above is simply discarded in that case.
    if not logger.handlers:
        logger.addHandler(console_handler)

    return logger
