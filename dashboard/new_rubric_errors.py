"""How the errors of the rubric engine (rubric/) are told to the site: one place, for every address of /api/new/rubric*."""
from __future__ import annotations

from rubric import deliver, draft, patches, remarks

from . import new_jobs
from .new_requests import CONFLICT, NOT_FOUND, err


def error_of(e: Exception):
    """(body, status) of the errors of the rubric engine, or None for any other exception (the caller raises it).
    FileNotFoundError 404, ValueError 400; a run held by someone else (`draft.Busy`: who, since), an OneDrive conflict copy
    (`draft.Conflict`: names), a patch of a dilemma that no longer fits the table (`patches.PatchFailed`), a job running here (`new_jobs.Running`), a delivery that did not happen (`NotDelivered`),
    one that happened in part (`PartlyDelivered`: written, notWritten) and one that changes the points of graded works
    (`PointsChange`: count, now, new) are all 409."""
    if isinstance(e, draft.Busy):
        return err(str(e), CONFLICT, who=e.who, since=e.since.isoformat(timespec="seconds"))
    if isinstance(e, patches.PatchFailed):
        return err(str(e), CONFLICT)
    if isinstance(e, draft.Conflict):
        return err(str(e), CONFLICT, names=e.names)
    if isinstance(e, new_jobs.Running):
        return err(str(e), CONFLICT)
    if isinstance(e, deliver.PointsChange):
        return err(str(e), CONFLICT, count=e.count, now=e.now, new=e.new)
    if isinstance(e, deliver.PartlyDelivered):
        return err(str(e), CONFLICT, written=e.written, notWritten=e.not_written)
    if isinstance(e, deliver.NotDelivered):
        return err(str(e), CONFLICT)
    if isinstance(e, FileNotFoundError):
        return err(str(e), NOT_FOUND)
    if isinstance(e, remarks.Rejected):
        return err(str(e), kind="content")                 # the remark itself is refused: the site never sends it again
    if isinstance(e, ValueError):
        return err(str(e))
    return None
