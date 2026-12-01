# Entry point for "python3 -m reqsquat", which is how the tool is meant to
# be run from a checkout without installing anything.

import sys

from .cli import main

sys.exit(main())
