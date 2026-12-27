def describe(value):
    name = None

    match value:
        case 0:
            log("zero")

            return "nothing"
        case [first, *_]:
            name = first

            if name:
                return name
        case _:
            pass

    print(name)
