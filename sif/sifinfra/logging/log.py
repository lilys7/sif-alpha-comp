from sif.sifinfra.logging.config import LOG_TYPES, LOG_SOURCE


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
