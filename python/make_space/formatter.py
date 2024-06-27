import parso

from ._core import editor2


def make_space(text: str) -> str:
    module = parso.parse(text)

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

    return module.get_code()
