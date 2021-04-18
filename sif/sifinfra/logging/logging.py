from datetime import datetime
from functools import partial
from typing import List, Optional

from sif.sifinfra.logging.log import Log
from sif.siftools.data_utils import execute_query


def write_log(description: str, type: int, source: int) -> bool:
    """
    Write a log to the logs table.

    Parameters:
      -  Description: Information about the log
      -  Type: Type of log, see config file for correct type
      -  Source: Source of log, see config file for correct mapping
    """

    query = """INSERT INTO logs (description, type, source)
               VALUES (%s, %s, %s);"""
    execute_query(
        query, (description, type, source), commit=True)


debug = partial(write_log, type=1)
info = partial(write_log, type=2)
warning = partial(write_log, type=3)
error = partial(write_log, type=4)
critical = partial(write_log, type=5)


def get_log(id: int) -> Log:
    """
    Gets a log from the logs table.

    Parameters:
      -  ID: ID of log in table.

    Output:
      -  Log object of log
    """

    query = """SELECT * FROM logs WHERE id = %s;"""
    results = execute_query(query, (str(id),))

    if results is None:
        raise KeyError(f"No log found with id of {id}")
    else:
        data = results[1][0]

    return Log(data[0], data[1], data[2], data[3], data[4])


def get_all_logs(log_type: Optional[int] = None,
                 source: Optional[int] = None,
                 time_start: Optional[datetime] = None,
                 time_end: Optional[datetime] = None,
                 limit: Optional[int] = 100) -> List[Log]:
    """
    Gets all logs from table with filter options.

    Parameters:
      -  logtype: Integer corresponding to log type
      -  source: Integer corresponding to log source
      -  timeStart: Datetime object for start date
      -  timeEnd: Datetime object for end date
      -  limit: Max amount of logs returned

    Returns:
      -  List of Logs matching the given filters.
    """

    query = "SELECT * FROM logs"
    flags = []
    args = []

    if log_type is not None:
        flags.append("type = %s")
        args.append(log_type)

    if source is not None:
        flags.append("source = %s")
        args.append(source)

    if time_start is not None:
        flags.append("time > %s")
        args.append(time_start)

    if time_end is not None:
        flags.append("time < %s")
        args.append(time_end)

    if len(flags) > 0:
        query += " WHERE " + " AND ".join(flags)
    query += " ORDER BY time DESC LIMIT %s;"
    args.append(limit)

    results = execute_query(query, tuple(args))

    if results is None:
        raise KeyError(f"No log found with id of {id}")
    else:
        data = results[1]

    logs = []
    for log in data:
        logs.append(Log(log[0], log[1], log[2], log[3], log[4]))
    return logs
