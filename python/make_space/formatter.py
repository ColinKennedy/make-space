"""Parse and edit Python source code to add extra newlines."""

import parso

from ._core import editor2


def make_space(text: str) -> str:
    """Add whitespace to ``text`` for Python control flow nodes.

    Args:
        text: The Python source code to check.

    Raises:
        RuntimeError: If ``text`` could not be parsed.

    Returns:
        The original ``text`` but with extra newlines inserted.

    """
    grammar = parso.load_grammar()
    module = grammar.parse(text)  # type: ignore

    if list(grammar.iter_errors(module)):
        raise RuntimeError("Text could not be parsed.")

    for node in editor2.iter_all_children(module):
        if not editor2.is_control_flow_type(node):
            continue

        if editor2.is_last_child(node):
            if editor2.is_only_child(node):
                # If a control statement is by itself, it is probably in a function like
                #
                # def foo():
                #     return 'bar'
                #
                # We don't want to add a newline in this case because that'd go
                # against PEP8 / pylint.
                #
                continue

            editor2.set_leading_whitespace(node)

            continue

        editor2.set_whitespace(node)

    return module.get_code()  # type: ignore
