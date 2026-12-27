def black():
    a = 1

    # fmt: off
    if a:
        a = 2
    b = 1
    # fmt: on
    if b:
        pass

    return b


def ours():
    a = "# make-space: on"

    # make-space: off
    if a:
        text = "# make-space: on"
    b = 1
    # make-space: on
    b = 2

    return b


# fmt: off
def rest_of_file():
    a = 1
    return a
