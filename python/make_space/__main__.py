"""The starting point for the ``python -m make_space`` call."""

import logging
import sys

from ._core import cli, exception


_LOGGER = logging.getLogger("make_space")
_HANDLER = logging.StreamHandler(sys.stdout)
_HANDLER.setLevel(logging.DEBUG)
_FORMATTER = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
_HANDLER.setFormatter(_FORMATTER)
_LOGGER.addHandler(_HANDLER)
_LOGGER.setLevel(logging.WARNING)


try:
    cli.main(sys.argv[1:])
except exception.BaseError as error:
    print(f'{error.__class__.__name__}: {error}', file=sys.stderr)

    sys.exit(error.error_code)
