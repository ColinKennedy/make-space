"""Make sure formatting works as expected."""

import textwrap
import unittest

from make_space import formatter


class ControlFlow(unittest.TestCase):
    """Make sure all control flows work as expected. e.g. ``for``, ``if``."""

    def test_empty(self) -> None:
        """Don't change any code if the input is empty."""
        text = ""

        self.assertEqual(text, formatter.make_space(text))

    def test_for_loops(self) -> None:
        for text, expected in [
            (
                textwrap.dedent(
                    """\
                    for item in range(10):
                        print(item)
                    blah = 8
                    """
                ),
                textwrap.dedent(
                    """\
                    for item in range(10):
                        print(item)

                    blah = 8
                    """
                ),
            )
        ]:
            self.assertEqual(expected, formatter.make_space(text))


# TODO : Add this later
class SingleStatement(unittest.TestCase):
    pass
