"""Parse and edit Python source code to add extra newlines."""

import collections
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

    if _is_control_flow_statement(node):
        return not _get_previous_non_whitespace_sibling(node.parent)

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


def _get_previous_non_whitespace_sibling(node):
    current = node

    while current:
        if not isinstance(current, python_tree.Newline):
            print(f"DEBUGPRINT[10]: editor2.py:290: current={current}")
            return current

        current = current.get_previous_sibling()

    return None


def _set_leading_whitespace(node: tree.BaseNode) -> None:
    """Remove leading whitespace to ``node``. Re-add whitespace if needed.

    Args:
        node: The parso data to modify.

    """
    if hasattr(node, "children"):  # Consecutive keywords don't trigger this if-block
        _remove_leading_newlines(node)

    if not _is_first_child(node) and not _has_important_previous_sibling(node):
        if not hasattr(node, "children"):
            node = node.parent

        node.children.insert(0, python_tree.Newline("\n", (0, 0)))


def is_only_child(node: tree.BaseNode) -> bool:
    """Check if ``node`` is the only non-whitespace related child.

    Args:
        node: Some parso data. We check the parent's children.

    Returns:
        If ``node`` is alone, return ``True``.

    """
    if _is_control_flow_statement(node):
        if _get_previous_non_whitespace_sibling(node.parent):
            return False

        return True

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


def _is_last_line(node: tree.BaseNode) -> bool:
    pass


def _is_compound(node: tree.BaseNode) -> bool:
    _STATEMENT_MARKER = "simple_stmt"
    print(sorted(dir(node)))
    print(node)
    print(node.type)
    if not isinstance(node, python_tree.PythonNode):
        return False

    child = node.children[1]

    if not isinstance(child, python_tree.PythonNode):
        return False

    return child.type == _STATEMENT_MARKER



class _Frame(typing.NamedTuple):
    node: tree.BaseNode
    index: int


def _get_leading_index_for_whitespace(node: tree.BaseNode) -> list[_Frame]:
    if _is_control_flow_statement(node):
        parent = node.parent
        position_in_parent = parent.children.index(node)

        grand = parent.parent
        position_in_grand = grand.children.index(parent)

        return [
            _Frame(parent, position_in_parent),
            _Frame(grand, position_in_grand),
        ]

    # if _is_compound(node.parent):
    #     raise ValueError(node)
    #     # NOTE: This might not actually be good enough for all edge cases. Revisit?
    #     node = node.parent
    #     index = node.parent.index(node)

    parent = node.parent
    position_in_parent = parent.children.index(node)

    return [_Frame(parent, position_in_parent)]


def _get_index_for_whitespace(node: tree.BaseNode) -> tuple[tree.BaseNode, int]:
    parent = node.parent

    try:
        index = parent.children.index(node)
    except IndexError:
        for child in parent.children:
            if isinstance(child, tree.PythonNode):
                print("FOUND")

        return [parent, index]

    return [parent, index]


def _has_leading_whitespace(frames):
    node, index = frames[-1]
    previous_node = node.children[index - 1]
    count = 0

    for child in reversed(previous_node.children):
        if not isinstance(child, python_tree.Newline):
            break

        count += 1

    return count >= 2


def _clear_leading_whitespace(frames):
    node, index = frames[-1]
    previous_node = node.children[index - 1]
    count = 0

    for child in reversed(previous_node.children):
        if not isinstance(child, python_tree.Newline):
            break

        count += 1

    if count == 1:
        # There's one (mandatory newline, don't delete it)
        return

    previous_node.children[:] = previous_node.children[:-1 * count]

    # for node, index in frames:
    #     if not hasattr(node, "children"):
    #         continue
    #
    #     previous_node = node.children[index - 1]
    #     # for child in reversed(node.children[:index + 1]):
    #     #     if isinstance(node, python_tree.PythonNode):
    #     #         for subchild in reversed(node.children):
    #     #         raise RuntimeError()
    #     #     elif isinstance(node, python_tree.Newline):
    #     #         raise RuntimeError()
    #     #
    #     #     break
    #
    # # TODO : Check if off-by-one here
    # print(f"DEBUGPRINT[7]: editor2.py:111: end={end}")
    # print(f"DEBUGPRINT[5]: editor2.py:432: node={node}")
    # print(f"DEBUGPRINT[6]: editor2.py:433: node.children[:end]={node.children[:end]}")
    # for child in reversed(node.children[:end]):
    #     print(f"DEBUGPRINT[4]: editor2.py:435: child={child}")
    #     if isinstance(child, python_tree.Newline):
    #         count += 1
    #
    #         continue
    #
    #     break
    #
    # leading_index = end - 1
    # print(f"DEBUGPRINT[13]: editor2.py:444: leading_index={leading_index}")
    #
    # print(f"DEBUGPRINT[14]: editor2.py:447: count={count}")
    # for _ in range(count):
    #     print(f"DEBUGPRINT[12]: editor2.py:447: node.children={node.children}")
    #     node.children.pop(leading_index)
    #
    # print(f"DEBUGPRINT[8]: editor2.py:447: node={node}")


def set_whitespace(node: tree.BaseNode, allow_multiple_whitespace=False) -> None:
    # """Remove leading and trailing whitespace to ``node``. Re-add whitespace if needed.
    #
    # Args:
    #     node: The parso data to modify.
    #
    # """
    parent = node.parent
    frames = _get_leading_index_for_whitespace(node)

    if not allow_multiple_whitespace:
        _clear_leading_whitespace(frames)

    if not _has_leading_whitespace(frames):
        index = parent.children.index(node)
        parent, index = _get_index_for_whitespace(node)
        parent.children.insert(index, python_tree.Newline("\n", (0, 0)))

    print(f"DEBUGPRINT[22]: editor2.py:525: node={node}")
    # if not _is_last_line(node):
    #     if not allow_multiple_whitespace:
    #         _clear_leading_whitespace(parent, index)
    #
    #     if not _has_leading_whitespace(parent, index):
    #         parent.children.insert(index, python_tree.Newline("\n", (0, 0)))
