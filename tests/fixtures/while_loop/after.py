def _c3_merge(sequences, cls, context):
    result = []

    while True:
        sequences = []

        if not sequences:
            return result
