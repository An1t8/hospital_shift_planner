import logging
import os

from datetime import datetime
from pathlib import Path


def setup_logging(name):
    log_directory = Path(__file__).parent.parent / "logs"

    log_directory.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

    process_id = os.getpid()

    file_name = f"{name}_{timestamp}_{process_id}.log"

    log_path = log_directory / file_name

    logging.basicConfig(
        filename=log_path,
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | PID: %(process)d | %(message)s",
        encoding="utf-8"
    )