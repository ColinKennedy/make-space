import typing

from parso import tree
from parso.python import tree as python_tree
import parso


def _remove_trailing_newlines(node):
    index = -1

    for child in reversed(node.children):
        if isinstance(child, python_tree.Newline):
            index += 1

            continue

        break

    node.children[:] = node.children[:len(node.children) - index]


def is_last_child(node: tree.NodeOrLeaf) -> bool:
    for child in reversed(node.parent.children):
        if isinstance(child, python_tree.Newline):
            continue

        print(f"DEBUGPRINT[4]: editor2.py:27: node={node}")
        if node == child:
            return True

        return False

    return False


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


def set_trailing_whitespace(node: tree.NodeOrLeaf) -> None:
    _remove_trailing_newlines(node)
    node.children.append(python_tree.Newline("\n", (0, 0)))
