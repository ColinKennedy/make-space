import os

if os.name == "nt":
    import winreg


def main():
    """Do the thing."""
    value = os.getcwd()

    if value:
        print(value)

    return value


if __name__ == "__main__":
    main()
