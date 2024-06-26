# TODO : Remove this later

import ast
import typing

import astroid
from astroid.nodes import node_classes
print(sorted(dir(node_classes)))


class ControlFlows(ast.NodeTransformer):
    def visit_For(self, node) -> None:
        print("NODE", node)
        print(sorted(dir(node)))
        print(node.body)

        return node


def _is_comment(node: astroid.NodeNG) -> bool:
    return isinstance(node, node_classes.Comment)


def is_only_child(node: astroid.NodeNG) -> bool:
    for sibling in node.parent.get_children():
        if sibling == node:
            continue

        if _is_comment(sibling):
            continue

        return False

    return True


def iter_children(node: astroid.NodeNG) -> typing.Generator[None, None, astroid.NodeNG]:
    stack = [node]
    seen: set[astroid.NodeNG] = set()

    while stack:
        current = stack.pop()

        if current in seen:
            continue

        yield current

        stack.extend(reversed(list(current.get_children())))
