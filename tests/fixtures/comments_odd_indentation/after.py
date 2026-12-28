def function():
    value = 1

        # Too deep, but there is no block above it
    if value:
        value = 2

# if disabled:
#     value = 3
    return value
