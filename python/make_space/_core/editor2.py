import typing

from parso import tree
from parso.python import tree as python_tree
import parso

# TODO : Add type-hints


def _has_important_previous_sibling(node):
    """bool: Check if `node` has a sibling node that isn't just whitespace."""
    print("STRTING IMPOjla,", node)
    if not node.parent:
        print("NOT PARENT, stop")
        return False

    leaf = node.get_previous_sibling()

    while leaf:
        if _is_special(leaf):
            print("FOUND SPECIAL", leaf)
            return True

        leaf = leaf.get_previous_sibling()

    if _is_special(node.parent):
        print("IS SPECIAL, skipping")
        print(node)
        print(node.parent)
        return False

    if isinstance(node.parent, python_tree.Function):
        print("SKIPPPPP PARENT IS FUNCTION", node)
        return False

    print("CUHECKING SIBLING", _has_important_previous_sibling(node.parent))
    return _has_important_previous_sibling(node.parent)


def _is_docstring(node):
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


def _is_first_child(node):
    return node.parent.children[0] == node


def _is_special(node):
    """bool: Check if `node` is an actual Python statement or compound that contains a statement."""
    if isinstance(node, python_tree.Newline):
        return False

    if _is_docstring(node):
        return True

    if isinstance(node, python_tree.PythonNode):
        print("CHECKING DOWN", node.children)
        # Is a compound node that needs to be traversed
        return any(_is_special(child) for child in node.children)

    return isinstance(node, (python_tree.Scope, python_tree.Flow, python_tree.ExprStmt))


# PYTHONPATH=$PWD/python:$PYTHONPATH python -m unittest tests.test_format.Scenarios.test_single_control_flow

def _is_last_child(node):
    for child in reversed(node.parent.children):
        if isinstance(child, python_tree.EndMarker):
            continue

        return child == node

    return False


def _remove_leading_newlines(node):
    index = 0

    for child in node.children:
        if isinstance(child, python_tree.Newline):
            index += 1

            continue

        break

    node.children[:] = node.children[index:]


def _remove_trailing_newlines(node):
    index = -1

    for child in reversed(node.children):
        if isinstance(child, python_tree.Newline):
            index += 1

            continue

        break

    node.children[:] = node.children[:len(node.children) - index]


def _is_generic_node(node):
    """bool: Check if the node doesn't have a special class but still may need a newline."""
    if isinstance(node, python_tree.Keyword) and node.value in (
        "break",
        "continue",
        "return",
        "yield",
    ):
        return True
    elif isinstance(node, python_tree.KeywordStatement) and node.keyword == "raise":
        return True

    return False


def is_control_flow_type(node):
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
        )
    ):
        return True

    if _is_generic_node(node):
        return True

    return False


def is_last_child(node: tree.NodeOrLeaf) -> bool:
    for child in reversed(node.parent.children):
        if isinstance(child, python_tree.Newline):
            continue

        if node == child:
            return True

        return False

    return False


def is_only_child(node: tree.NodeOrLeaf) -> bool:
    children = [
        child
        for child in node.parent.children
        if not isinstance(child, python_tree.Newline)
    ]

    return children == [node]


def iter_all_children(
    node: tree.NodeOrLeaf,
) -> typing.Generator[None, None, tree.NodeOrLeaf]:
    stack = [node]
    seen: set[parso.Node] = set()

    while stack:
        current = stack.pop()

        if current in seen:
            continue

        yield current

        if hasattr(current, "children"):
            stack.extend(reversed(current.children))


def set_leading_whitespace(node):
    _remove_leading_newlines(node)

    if not _is_first_child(node) and not _has_important_previous_sibling(node):
        node.children.insert(0, python_tree.Newline("\n", (0, 0)))


def set_whitespace(node: tree.NodeOrLeaf) -> None:
    if _is_generic_node(node):
        node = node.parent.parent

    set_leading_whitespace(node)

    _remove_trailing_newlines(node)

    if not _is_last_child(node):
        node.children.append(python_tree.Newline("\n", (0, 0)))
