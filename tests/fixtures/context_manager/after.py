@contextlib.contextmanager
def keep():
    original = get()

    try:
        yield
    finally:
        restore(original)
