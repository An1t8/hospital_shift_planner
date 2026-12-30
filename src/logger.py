"""Record application and worker activity in separate log files."""

import logging
import os
from datetime import datetime
from pathlib import Path


def setup_logging(name):
    """
    Create a log file identified by time and process ID.

    :param name: Process label used in the file name.
    :raises OSError: If the log directory or file cannot be created.
    """
    directory = Path(__file__).resolve().parents[1] / "logs"
    directory.mkdir(exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S_%f")
    logging.basicConfig(
        filename=directory / f"{name}_{timestamp}_{os.getpid()}.log",
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | PID: %(process)d | %(threadName)s | %(message)s",
        encoding="utf-8"
    )
