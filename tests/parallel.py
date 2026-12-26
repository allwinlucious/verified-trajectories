"""The requests of an exact check, on all processors of the machine."""
import os
from concurrent.futures import ProcessPoolExecutor


def named(job):
    function, request = job
    try:
        return function(*request)
    except Exception as error:
        error.add_note(f"request {request[0]}")
        raise


def each(function, requests, chunk=8):
    """function(*request) for each request, a tuple that begins with the request's name, given in the order of the
    requests, so that what a check counts and prints does not depend on the number of processors. An exception of a
    call is raised at the place of its request, with the name in a note. `function` has to be a function of a module."""
    jobs = [(function, request) for request in requests]
    with ProcessPoolExecutor(len(os.sched_getaffinity(0))) as pool:
        yield from pool.map(named, jobs, chunksize=chunk)
