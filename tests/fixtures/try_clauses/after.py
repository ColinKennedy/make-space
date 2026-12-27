def run():
    result = set()

    try:
        for node in nodes():
            result.add(node)
    except ValueError:
        log()

        raise
    except (KeyError, TypeError) as error:
        raise RuntimeError() from error
    else:
        result.clear()

        return None
    finally:
        if result:
            pass

        close()

    return result
