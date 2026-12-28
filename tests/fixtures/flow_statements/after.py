def generate():
    first = yield
    second = yield first

    yield first

    yield from second
    print(first)

    return
