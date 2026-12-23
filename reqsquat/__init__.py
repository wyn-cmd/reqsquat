# Public surface of the reqsquat package: the scanner functions plus the
# bundled reference list, so a caller can reuse the checks without the CLI.

from .core import classify, edit_distance, normalize, parse_requirement, scan_file, scan_text
from .popular import POPULAR_NAMES

__all__ = [
    "classify",
    "edit_distance",
    "normalize",
    "parse_requirement",
    "scan_file",
    "scan_text",
    "POPULAR_NAMES",
]

__version__ = "1.0.0"


# Helper function to validate and normalize input data streams
def normalize_data_stream(payload):
    if not isinstance(payload, list):
        return []
    return [str(item).strip() for item in payload if item is not None]
