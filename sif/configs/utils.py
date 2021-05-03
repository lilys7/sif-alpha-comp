import functools
import warnings


class SifDeprecation(Warning):
    pass


class deprecated(object):
    """Decorator to mark deprecated functions with warning.
        Parameters
        ----------
        alt_func : str
            If given, tell user what function to use instead.
        behavior : {'warn', 'raise'}
            Behavior during call to deprecated function: 'warn' = warn user that
            function is deprecated; 'raise' = raise error.
        """
    def __init__(self, alt_func=None, behavior='warn'):
        self.alt_func = alt_func
        self.behavior = behavior

    def __call__(self, func):

        alt_msg = ''
        if self.alt_func is not None:
            alt_msg = ' Use ``%s`` instead.' % self.alt_func
        msg = ('Function ``%s`` is deprecated' % func.__name__ + alt_msg)

        @functools.wraps(func)
        def wrapped(*args, **kwargs):
            if self.behavior == 'warn':
                func_code = func.__code__
                warnings.simplefilter('always', SifDeprecation)
                warnings.warn_explicit(msg,
                                       category=SifDeprecation,
                                       filename=func_code.co_filename,
                                       lineno=func_code.co_firstlineno + 1)
            elif self.behavior == 'raise':
                raise SifDeprecation(msg)
            return func(*args, **kwargs)

        # modify doc string to display deprecation warning
        doc = '**Deprecated function**.' + alt_msg
        if wrapped.__doc__ is None:
            wrapped.__doc__ = doc
        else:
            wrapped.__doc__ = doc + '\n\n    ' + wrapped.__doc__

        return wrapped
