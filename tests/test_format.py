"""Make sure formatting works as expected."""

import textwrap
import unittest

from make_space import formatter


class Bugs(unittest.TestCase):
    """Make sure certain bugs are fixed and work correctly."""

    def test_escaped_string(self) -> None:
        r"""Don't mess with statements that use \."""
        code = textwrap.dedent(
            """
            inf_msg = "Foo " \
                      "Bar"
            """
        ).strip()

        expected = code

        self.assertEqual(expected, formatter.make_space(code))

    def test_elif(self) -> None:
        """Treat elif separately from if statements."""
        code = textwrap.dedent(
            """
            if False:
                return 8
            elif False:
                return 'asdf'
            """
        ).strip()

        expected = code

        self.assertEqual(expected, formatter.make_space(code))

    def test_try_except_001(self) -> None:
        """Treat except separately from try statements."""
        code = textwrap.dedent(
            """
            try:
                for infnode in decnode.infer():
                    result.add(infnode.qname())
            except exceptions.InferenceError:
                continue
            """
        ).strip()

        expected = code

        self.assertEqual(expected, formatter.make_space(code))

    def test_try_except_002(self) -> None:
        """Treat finally separately from try/except statements."""
        code = textwrap.dedent(
            """
            try:
                for infnode in decnode.infer():
                    result.add(infnode.qname())
            except exceptions.InferenceError:
                pass
            finally:
                continue
            """
        ).strip()

        expected = code

        self.assertEqual(expected, formatter.make_space(code))

    def test_try_except_003(self) -> None:
        """Add newlines to statements that need them, per-block."""
        code = textwrap.dedent(
            """
            try:
                for infnode in decnode.infer():
                    result.add(infnode.qname())
            except exceptions.InferenceError:
                pass
            finally:
                if thing:
                    pass
                continue
            """
        ).strip()

        expected = textwrap.dedent(
            """
            try:
                for infnode in decnode.infer():
                    result.add(infnode.qname())
            except exceptions.InferenceError:
                pass
            finally:
                if thing:
                    pass

                continue
            """
        ).strip()

        self.assertEqual(expected, formatter.make_space(code))

    def test_while_after_statement(self) -> None:
        """Add lines wherever needed."""
        code = textwrap.dedent(
            """
            def _c3_merge(sequences, cls, context):
                result = []
                while True:
                    sequences = []
                    if not sequences:
                        return result
            """
        ).strip()

        expected = textwrap.dedent(
            """
            def _c3_merge(sequences, cls, context):
                result = []

                while True:
                    sequences = []

                    if not sequences:
                        return result
            """
        ).strip()

        self.assertEqual(expected, formatter.make_space(code))


class ControlExpressions(unittest.TestCase):
    """A series of tests for control flow statements that contain expressions."""

    def test_empty(self) -> None:
        """Don't change any code if the input is empty."""
        text = ""

        self.assertEqual(text, formatter.make_space(text))

    def test_expression_001(self) -> None:
        """Test that an if condition with an expression works correctly."""
        code = textwrap.dedent(
            """
            if some_function('asdf'):
                return 8
            """
        ).strip()

        expected = code

        self.assertEqual(expected, formatter.make_space(code))

    def test_expression_002(self) -> None:
        """Test that an if condition with an expression works correctly."""
        code = textwrap.dedent(
            """
            def foo():
                if some_function('asdf'):
                    return 8
            """
        ).strip()

        expected = code

        self.assertEqual(expected, formatter.make_space(code))

    def test_expression_003(self) -> None:
        """Test that an if condition with an expression works correctly."""
        code = textwrap.dedent(
            """
            def foo():
                def inner():
                    yield
                if some_function('asdf'):
                    return 8
            """
        ).strip()

        expected = textwrap.dedent(
            """
            def foo():
                def inner():
                    yield

                if some_function('asdf'):
                    return 8
            """
        ).strip()

        self.assertEqual(expected, formatter.make_space(code))

    def test_for_loops(self) -> None:
        """Make sure for-loops space newlines as expected."""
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
            ),
            (
                textwrap.dedent(
                    """\
                    blah = 8
                    for item in range(10):
                        print(item)
                    """
                ),
                textwrap.dedent(
                    """\
                    blah = 8

                    for item in range(10):
                        print(item)
                    """
                ),
            ),
            (
                textwrap.dedent(
                    """\
                    blah = 7
                    for item in range(10):
                        print(item)
                    blah = 8
                    """
                ),
                textwrap.dedent(
                    """\
                    blah = 7

                    for item in range(10):
                        print(item)

                    blah = 8
                    """
                ),
            ),
        ]:
            self.assertEqual(expected, formatter.make_space(text))


class Scenarios(unittest.TestCase):
    """Various source-code and their expected "fixed" states."""

    def test_indentation(self) -> None:
        """Handle indented code the same as if it were not indented."""
        code = textwrap.dedent(
            """\
                    for foo in bar:
                        if thing:
                            break
                        if blah:
                            more()
                            continue


                        print("FIZZ!")
            """
        )

        expected = textwrap.dedent(
            """\
                    for foo in bar:
                        if thing:
                            break

                        if blah:
                            more()

                            continue

                        print("FIZZ!")
            """
        )

        self.assertEqual(expected, formatter.make_space(code))

    def test_single_control_statement(self) -> None:
        """Make sure a function with 1 flow-statement does not add a newline."""
        code = textwrap.dedent(
            """
            def another():
                more()
                return 'asdf'
            """
        ).strip()

        expected = textwrap.dedent(
            """
            def another():
                more()

                return 'asdf'
            """
        ).strip()

        self.assertEqual(expected, formatter.make_space(code))

    def test_nested_function(self) -> None:
        """Make sure multiple flow-statements adds a newline."""
        code = textwrap.dedent(
            '''
            def foo():
                def another():
                    """asdfasdfsfd"""
                    if 'XXX': pass
                    return 'asdf'
                raise ValueError('asdf')
            '''
        ).strip()

        expected = textwrap.dedent(
            '''
            def foo():
                def another():
                    """asdfasdfsfd"""
                    if 'XXX': pass

                    return 'asdf'

                raise ValueError('asdf')
            '''
        ).strip()

        self.assertEqual(expected, formatter.make_space(code))

    def test_complex_001(self) -> None:
        """Make sure newlines are added wherever needed."""
        code = textwrap.dedent(
            """
            def function():
                def inner():
                    if 'asfd': pass
                    # asdfasdf
                    # asdfasfdad
                    yield 0
                thing = 'asdf'
                # asdfasfd
                yield 'asfd'
                while False:
                    pass
            """
        ).strip()

        expected = textwrap.dedent(
            """
            def function():
                def inner():
                    if 'asfd': pass

                    # asdfasdf
                    # asdfasfdad
                    yield 0

                thing = 'asdf'

                # asdfasfd
                yield 'asfd'

                while False:
                    pass
            """
        ).strip()

        self.assertEqual(expected, formatter.make_space(code))

    def test_with(self) -> None:
        """Make sure ``with`` blocks work as expected."""
        code = textwrap.dedent(
            """
            def another():
                foo = []
                with Blah():
                    pass
            """
        ).strip()

        expected = textwrap.dedent(
            """
            def another():
                foo = []

                with Blah():
                    pass
            """
        ).strip()

        self.assertEqual(expected, formatter.make_space(code))
