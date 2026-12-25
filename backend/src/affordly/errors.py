"""One error shape for the whole API: {"error": {"code", "message", "fields"?}}."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

logger = logging.getLogger("affordly")

LIBRARY_MESSAGES = {
    "LOGIN_BAD_CREDENTIALS": "That email and password do not match.",
    "REGISTER_USER_ALREADY_EXISTS": "There is already an account with that email. Try logging in.",
}
STATUS_ERRORS = {
    401: ("not_signed_in", "Please log in to continue."),
    404: ("not_found", "We could not find that."),
    413: ("file_too_large", "That file is too big. The limit is 2 MB."),
    405: ("method_not_allowed", "That action is not available here."),
}


FIELD_MESSAGES = {
    "missing": "This is needed.",
    "string_too_short": "This is needed.",
    "string_too_long": "That is too long.",
    "greater_than": "Enter a bigger number.",
    "greater_than_equal": "Enter a bigger number.",
    "less_than_equal": "That number is too big.",
}


class AppError(Exception):
    def __init__(self, status: int, code: str, message: str, *, field: str | None = None) -> None:
        super().__init__(code)
        self.status = status
        self.code = code
        self.message = message
        self.field = field


def not_found(what: str) -> AppError:
    return AppError(404, "not_found", f"We could not find that {what}.")


def error_response(
    status: int, code: str, message: str, fields: dict[str, str] | None = None
) -> JSONResponse:
    body: dict[str, object] = {"code": code, "message": message}
    if fields:
        body["fields"] = fields
    return JSONResponse({"error": body}, status_code=status)


async def handle_app_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, AppError)  # noqa: S101
    fields = {exc.field: exc.message} if exc.field else None
    return error_response(exc.status, exc.code, exc.message, fields)


async def handle_http_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, HTTPException)  # noqa: S101
    detail: object = exc.detail
    if isinstance(detail, dict) and detail.get("code") == "REGISTER_INVALID_PASSWORD":
        reason = str(detail["reason"])
        return error_response(422, "invalid_input", reason, {"password": reason})
    if isinstance(detail, str) and detail in LIBRARY_MESSAGES:
        return error_response(exc.status_code, detail.lower(), LIBRARY_MESSAGES[detail])
    code, message = STATUS_ERRORS.get(
        exc.status_code, ("request_failed", "That did not work. Please try again.")
    )
    return error_response(exc.status_code, code, message)


async def handle_validation_error(_: Request, exc: Exception) -> JSONResponse:
    # The default handler echoes the submitted values back. We only name the fields.
    assert isinstance(exc, RequestValidationError)  # noqa: S101
    fields = {
        ".".join(str(part) for part in error["loc"][1:]) or "body": _plain(
            error["type"], error["msg"]
        )
        for error in exc.errors()
    }
    return error_response(
        422, "invalid_input", "Some details need fixing. Check the marked fields.", fields
    )


def _plain(kind: str, message: str) -> str:
    """Our own validators already use plain words. The library's messages do not."""
    if kind == "value_error":
        return message.removeprefix("Value error, ")
    return FIELD_MESSAGES.get(kind, "Check this one.")


async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled %s on %s %s", type(exc).__name__, request.method, request.url.path)
    return error_response(500, "server_error", "Something broke on our side. Please try again.")


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, handle_app_error)
    app.add_exception_handler(HTTPException, handle_http_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(Exception, handle_unexpected_error)
