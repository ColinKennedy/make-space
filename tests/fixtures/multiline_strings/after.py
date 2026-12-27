def function():
    text = """
    if this:
        is_not = "code"
    return "neither"


    """

    if text:
        text = f"""
{text}


return
"""

    return text
