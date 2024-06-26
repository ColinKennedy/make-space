import ast

from ._core import editor


def make_space(text: str) -> str:
    tree = ast.parse(text)

    transformer = editor.ControlFlows()
    tree = transformer.visit(tree)

    return ast.unparse(tree)
