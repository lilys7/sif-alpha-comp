from log import Log
from typing import Optional, Dict, List
from datetime import datetime
from sif.siftools.sif_utils import execute_query


def write_log(description: str, type: int, source: int) -> bool:
    """
    Write a log to the logs table.

    Parameters:
      -  Description: Information about the log
      -  Type: Type of log, see config file for correct type
      -  Source: Source of log, see config file for correct mapping

    Output:
      -  None?
    """

    query = """INSERT INTO logs (description, time, type, source)
               VALUES (%s, %s, %s, %s);"""
    results = execute_query(
        query, (description, datetime.now(), type, source), commit=True)

    # Execute query doesn't return true/false on null completion, so
    # I guess we just return true?
    return True


def get_log(id: int) -> Log:
    """
    Gets a log from the logs table.

    Parameters:
      -  ID: ID of log in table.

    Output:
      -  Log object of log (or None)
    """

    query = """SELECT * FROM logs WHERE id = %s;"""
    results = execute_query(query, str(id))

    if results is None:
        raise KeyError(f"No log found with id of {id}")
    else:
        data = results[1][0]

    return Log(data[0], data[1], data[2], data[3], data[4])


def get_all_logs(logtype: Optional[int] = None,
                 source: Optional[int] = None,
                 timeStart: Optional[datetime] = None,
                 timeEnd: Optional[datetime] = None,
                 limit: Optional[int] = 100) -> Dict:
    """
    Gets all logs from table with filter options.

    Parameters:
      -  logtype: Integer corresponding to log type
      -  source: Integer corresponding to log source
      -  timeStart: Datetime object for start date
      -  timeEnd: Datetime object for end date
      -  limit: Max amount of logs returned

    Output:
      -  None?
    """

    query = "SELECT * FROM logs"
    flags = []
    args = []

    if logtype is not None:
        flags.append("type = %s")
        args.append(logtype)

    if source is not None:
        flags.append("source = %s")
        args.append(source)

    if timeStart is not None:
        flags.append("time > %s")
        args.append(timeStart)

    if timeEnd is not None:
        flags.append("time < %s")
        args.append(timeEnd)

    if len(flags) > 0:
        query += " WHERE " + " AND ".join(flags)

    results = execute_query(query, tuple(args))

    if results is None:
        raise KeyError(f"No log found with id of {id}")
    else:
        data = results[1]

    logs = []
    for log in data:
        logs.append(Log(log[0], log[1], log[2], log[3], log[4]))

    return logs


if __name__ == "__main__":
    print(get_all_logs())
