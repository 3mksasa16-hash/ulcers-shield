"""Validation errors must remain JSON-safe even for malformed NaN/Infinity input."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


def install_validation_handler(app: FastAPI):
    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        # Input/ctx may contain non-finite floats or ValueError objects. Retain
        # clear field locations and messages without echoing malformed values.
        return JSONResponse(
            status_code=422,
            content={
                "detail": [
                    {
                        "type": error["type"],
                        "loc": list(error["loc"]),
                        "msg": error["msg"],
                    }
                    for error in exc.errors()
                ]
            },
        )
