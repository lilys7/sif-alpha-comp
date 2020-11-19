from enum import Enum, unique, auto


@unique
class ExecutionAPIOption(Enum):
    ALPACA = auto()
    DOES_NOT_EXIST_YET = auto()
