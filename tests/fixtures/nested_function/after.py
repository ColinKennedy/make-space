def foo():
    def another():
        """asdfasdfsfd"""
        if 'XXX': pass

        return 'asdf'

    raise ValueError('asdf')
