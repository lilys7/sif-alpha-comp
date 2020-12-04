from enum import Enum, unique, auto

# TODO: Move declaration to portfolio.py file !!
@unique
class ExecutionAPIOption(Enum):
    ALPACA = auto()
    DOES_NOT_EXIST_YET = auto()
