"""Parse and edit Python source code to add extra newlines."""

import typing

from parso import tree
from parso.python import tree as python_tree


def _has_important_previous_sibling(node: tree.NodeOrLeaf) -> bool:
    """Check if ``node`` has a sibling node that isn't just whitespace.

    Args:
        node:
            The parso node to check. It could be a standalone node or a node
            that's within another container :class:`parso.python.tree.PythonNode`.

    """
    if not node.parent:
        return False

    leaf = node.get_previous_sibling()  # type: ignore

    while leaf:
        if _is_special(leaf):
            return True

        leaf = leaf.get_previous_sibling()

    if _is_special(node.parent):
        return False

    if isinstance(node.parent, python_tree.Function):
        return False

    return _has_important_previous_sibling(node.parent)


def _is_control_flow_statement(node: tree.NodeOrLeaf) -> bool:
    """Check if the node doesn't have a special class but still may need a newline.

    Args:
        node: A standalone or compound set of parso data to check.

    Returns:
        If ``node`` is control-flow related, return ``True``.

    """
    if isinstance(node, python_tree.Keyword) and node.value in (
        "break",
        "continue",
        "return",
        "yield",
    ):
        return True

    if isinstance(node, python_tree.KeywordStatement) and node.keyword == "raise":
        return True

    return False


def _is_docstring(node: tree.NodeOrLeaf) -> bool:
    """Check if ``node`` is a Python docstring.

    Args:
        node: Some parso node to check.

    Returns:
        If ``node`` is a class, function, or module docstring, return ``True``.

    """
    if not isinstance(node, python_tree.String):
        return False

    if not node.parent:
        return False

    parent = node.parent

    if not parent:
        return False

    for child in parent.children:
        if isinstance(child, python_tree.Newline):
            continue

        if child == node:
            return True

        break

    return False


def _is_first_child(node: tree.NodeOrLeaf) -> bool:
    """Check if ``node`` is the first non-whitespace child of some parent node.

    Args:
        node: The parso data to check. We assume it has a parent.

    Raises:
        RuntimeError: If ``node`` has no parent.

    Returns:
        If it's the first child return ``True``.

    """
    parent = node.parent

    if not parent:
        raise RuntimeError(f'Node "{node}" has no parent.')

    for child in parent.children:
        if isinstance(child, python_tree.Newline):
            continue

        return child == node

    return False


def _is_special(node: tree.NodeOrLeaf) -> bool:
    """Check if ``node`` is a Python statement or compound that contains a statement.

    Args:
        node: Some parso data to check / its children.

    Returns:
        If ``node`` or some inner child is special, return ``True``.

    """
    if isinstance(node, python_tree.Newline):
        return False

    if _is_docstring(node):
        return True

    if isinstance(node, python_tree.PythonNode):
        # Is a compound node that needs to be traversed
        return any(_is_special(child) for child in node.children)

    if isinstance(node, python_tree.Flow):
        return True

    return isinstance(node, python_tree.ExprStmt) and _is_control_flow_statement(node)


def _is_last_child(node: tree.BaseNode) -> bool:
    """Check if ``node`` is the last non-whitespace child of some parent node.

    Args:
        node: The parso data to check. We assume it has a parent.

    Returns:
        If it's the last child return ``True``.

    """
    for child in reversed(_get_parent(node).children):
        if isinstance(child, python_tree.EndMarker):
            continue

        return child == node

    return False


def _get_parent(node: tree.BaseNode) -> tree.BaseNode:
    """Find the parent of ``node``.

    Args:
        node: The hierarchy parso data to query a parent for.

    Raises:
        ValueError: If ``node`` has no parent.

    Returns:
        The found parent.

    """
    parent = node.parent

    if parent:
        return parent

    raise ValueError(f'Control flow "{node}" has no parent.')


def _remove_leading_newlines(node: tree.BaseNode) -> None:
    """Delete any starting newline-related nodes from ``node``.

    Args:
        node: Some parso data to modify.

    """
    index = 0

    for child in node.children:
        if isinstance(child, python_tree.Newline):
            index += 1

            continue

        break

    node.children[:] = node.children[index:]


def _remove_trailing_newlines(node: tree.BaseNode) -> None:
    """Delete any ending newline-related nodes from ``node``.

    Args:
        node: Some parso data to modify.

    """
    index = -1

    for child in reversed(node.children):
        if isinstance(child, python_tree.Newline):
            index += 1

            continue

        break

    node.children[:] = node.children[: len(node.children) - index]


def is_control_flow_type(node: tree.NodeOrLeaf) -> bool:
    """Check if ``node`` is "control flow that influences Python's indentation".

    Args:
        node: The parso data to check.

    Returns:
        If ``node`` ends in ``:`` and is control-flow related, return ``True``.

    """
    if isinstance(
        node,
        (
            python_tree.ForStmt,
            python_tree.IfStmt,
            python_tree.ReturnStmt,
            python_tree.TryStmt,
            python_tree.WhileStmt,
            python_tree.WithStmt,
            python_tree.YieldExpr,
        ),
    ):
        return True

    if _is_control_flow_statement(node):
        return True

    return False


# TODO : Maybe combine with ``_is_last_child``?
def is_last_child(node: tree.BaseNode) -> bool:
    """Check if ``node`` is the last non-whitespace child of some parent node.

    Args:
        node: The parso data to check. We assume it has a parent.

    Returns:
        If it's the last child return ``True``.

    """
    for child in reversed(_get_parent(node).children):
        if isinstance(child, python_tree.Newline):
            continue

        if node == child:
            return True

        return False

    return False


def is_only_child(node: tree.BaseNode) -> bool:
    """Check if ``node`` is the only non-whitespace related child.

    Args:
        node: Some parso data. We check the parent's children.

    Returns:
        If ``node`` is alone, return ``True``.

    """
    children = [
        child
        for child in _get_parent(node).children
        if not isinstance(child, python_tree.Newline)
    ]

    return children == [node]


def iter_all_children(node: tree.BaseNode) -> typing.Iterator[tree.BaseNode]:
    """Find all parso nodes, starting at ``node``.

    Note:
        This function is inclusive. ``node`` is the first yielded value.

    Args:
        node: Some parso data to search within.

    Yields:
        The found nodes and child nodes, if any.

    """
    stack = [node]
    seen: set[tree.BaseNode] = set()

    while stack:
        current = stack.pop()

        if current in seen:
            continue

        yield current

        if hasattr(current, "children"):
            stack.extend(
                reversed(
                    typing.cast(typing.Reversible[tree.BaseNode], current.children)
                ),
            )


def set_leading_whitespace(node: tree.BaseNode) -> None:
    """Remove leading whitespace to ``node``. Re-add whitespace if needed.

    Args:
        node: The parso data to modify.

    """
    if hasattr(node, "children"):  # Consecutive keywords don't trigger this if-block
        _remove_leading_newlines(node)

    if not _is_first_child(node) and not _has_important_previous_sibling(node):
        node.children.insert(0, python_tree.Newline("\n", (0, 0)))


def set_whitespace(node: tree.BaseNode) -> None:
    """Remove leading and trailing whitespace to ``node``. Re-add whitespace if needed.

    Args:
        node: The parso data to modify.

    """
    if _is_control_flow_statement(node):
        parent = _get_parent(node)
        node = _get_parent(parent)

    set_leading_whitespace(node)

    _remove_trailing_newlines(node)

    if not _is_last_child(node):
        node.children.append(python_tree.Newline("\n", (0, 0)))
