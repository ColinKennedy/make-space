import astroid


class ControlFlows(ast.NodeTransformer):
    def visit_For(self, node) -> None:
        print("NODE", node)
        print(sorted(dir(node)))
        print(node.body)

        return node
