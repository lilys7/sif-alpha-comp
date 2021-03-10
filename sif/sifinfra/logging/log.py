LOG_TYPES = {
    1: 'Debug',
    2: 'Info',
    3: 'Warning',
    4: 'Error',
    5: 'Critical'
}

LOG_SOURCE = {
    1: 'CELERY',
    2: 'DJANGO_BACKEND',
    3: 'ALPHA_POOL',
    4: 'SIF_LIVE',
    5: 'FEATURE_POOL',
    6: 'DATABASE'
}


class Log:
    """
    Represents a generic SIF log stored in the logs database.
    """

    def __init__(self, id, description, time, _type, _source):
        self.id = id
        self.description = description
        self.time = time
        self.type = LOG_TYPES[_type]
        self.source = LOG_SOURCE[_source]

    def __str__(self):
        return f"[{self.time}, {self.source}]({self.type}): {self.description}"
