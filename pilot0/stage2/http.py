"""Validation responses for the experimental API."""

from fastapi import Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from pilot0.stage2.scenarios import PREFIX


async def experimental_validation_error(request: Request, exc: RequestValidationError):
    if not request.url.path.startswith(PREFIX + "/"):
        return await request_validation_exception_handler(request, exc)
    # Invalid inputs can contain non-finite numbers that JSON responses cannot serialize.
    details = [{key: error[key] for key in ("loc", "msg", "type")} for error in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": details})
