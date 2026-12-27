import logging
from collections.abc import Mapping, Sequence
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)

VALIDATION_ERROR = "VALIDATION_ERROR"
NOT_FOUND = "NOT_FOUND"
FORBIDDEN = "FORBIDDEN"
PASSWORD_CHANGE_REQUIRED = "PASSWORD_CHANGE_REQUIRED"
AUTHENTICATION_REQUIRED = "AUTHENTICATION_REQUIRED"
INVALID_CREDENTIALS = "INVALID_CREDENTIALS"
INVALID_TOKEN = "INVALID_TOKEN"
BAD_REQUEST = "BAD_REQUEST"
EMAIL_ALREADY_REGISTERED = "EMAIL_ALREADY_REGISTERED"
LAST_ADMIN_REQUIRED = "LAST_ADMIN_REQUIRED"
INACTIVE_REFERENCE = "INACTIVE_REFERENCE"
INSUFFICIENT_STOCK = "INSUFFICIENT_STOCK"
SKU_ALREADY_EXISTS = "SKU_ALREADY_EXISTS"
APPOINTMENT_CONFLICT = "APPOINTMENT_CONFLICT"
INVALID_STATUS_TRANSITION = "INVALID_STATUS_TRANSITION"
SERVICE_ALREADY_SOLD = "SERVICE_ALREADY_SOLD"
SALE_ALREADY_CANCELLED = "SALE_ALREADY_CANCELLED"
INVALID_PERIOD = "INVALID_PERIOD"
REFERENCE_ALREADY_EXISTS = "REFERENCE_ALREADY_EXISTS"
PROFESSIONAL_HAS_OPEN_APPOINTMENTS = "PROFESSIONAL_HAS_OPEN_APPOINTMENTS"
APPOINTMENT_IN_PAST = "APPOINTMENT_IN_PAST"
APPOINTMENT_NOT_EDITABLE = "APPOINTMENT_NOT_EDITABLE"
REFERENCE_IN_USE = "REFERENCE_IN_USE"


class AppError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        errors: list[dict[str, str]] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.errors = errors or []

    def to_dict(self) -> dict[str, Any]:
        body: dict[str, Any] = {"code": self.code, "message": self.message}
        if self.errors:
            body["errors"] = self.errors
        return body


def not_found(message: str = "Recurso não encontrado.") -> AppError:
    return AppError(404, NOT_FOUND, message)


def validation_error(
    message: str = "Dados inválidos.",
    errors: list[dict[str, str]] | None = None,
) -> AppError:
    return AppError(422, VALIDATION_ERROR, message, errors)


def forbidden(message: str = "Acesso negado.") -> AppError:
    return AppError(403, FORBIDDEN, message)


def _field_path(location: Sequence[Any] | str | None) -> str:
    if not location:
        return "body"
    parts = [str(part) for part in location]
    if parts and parts[0] in {"body", "query", "path", "header", "cookie"}:
        parts = parts[1:]
    return ".".join(parts) if parts else "body"


def _translate_validation_error(error: Mapping[str, Any]) -> dict[str, str]:
    error_type = str(error.get("type", ""))
    ctx = error.get("ctx") or {}
    message = str(error.get("msg", "Valor inválido."))

    if error_type == "missing":
        translated = "Campo obrigatório."
    elif error_type == "extra_forbidden":
        translated = "Campo desconhecido."
    elif error_type == "string_too_short":
        translated = f"Deve ter pelo menos {ctx.get('min_length')} caracteres."
    elif error_type == "string_too_long":
        translated = f"Deve ter no máximo {ctx.get('max_length')} caracteres."
    elif error_type == "string_type":
        translated = "Texto inválido."
    elif error_type in {"int_parsing", "int_type"}:
        translated = "Número inteiro inválido."
    elif error_type in {"decimal_parsing", "decimal_type"}:
        translated = "Valor monetário inválido."
    elif error_type == "bool_parsing":
        translated = "Valor booleano inválido."
    elif error_type in {"uuid_parsing", "uuid_type"}:
        translated = "Identificador UUID inválido."
    elif error_type in {"date_parsing", "date_from_datetime_parsing", "date_type"}:
        translated = "Data inválida."
    elif error_type in {"datetime_parsing", "datetime_type"}:
        translated = "Data/hora inválida."
    elif error_type in {"enum", "literal_error"}:
        translated = "Valor inválido."
    elif error_type == "greater_than":
        translated = f"Deve ser maior que {ctx.get('gt')}."
    elif error_type == "greater_than_equal":
        translated = f"Deve ser maior ou igual a {ctx.get('ge')}."
    elif error_type == "less_than":
        translated = f"Deve ser menor que {ctx.get('lt')}."
    elif error_type == "less_than_equal":
        translated = f"Deve ser menor ou igual a {ctx.get('le')}."
    elif error_type == "value_error":
        translated = message
        for prefix in ("Value error, ", "Value error,"):
            if translated.startswith(prefix):
                translated = translated[len(prefix) :]
                break
    elif error_type == "json_invalid":
        translated = "JSON inválido."
    else:
        translated = "Valor inválido."

    return {"field": _field_path(error.get("loc")), "message": translated}


def _errors_payload(errors: Sequence[Mapping[str, Any]]) -> list[dict[str, str]]:
    return [_translate_validation_error(error) for error in errors]


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.to_dict())

    @app.exception_handler(RequestValidationError)
    async def handle_request_validation(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        raw_errors = list(exc.errors())
        if raw_errors and all(e.get("type") == "json_invalid" for e in raw_errors):
            return JSONResponse(
                status_code=400,
                content={"code": BAD_REQUEST, "message": "Requisição malformada."},
            )
        return JSONResponse(
            status_code=422,
            content={
                "code": VALIDATION_ERROR,
                "message": "Dados inválidos.",
                "errors": _errors_payload(raw_errors),
            },
        )

    @app.exception_handler(PydanticValidationError)
    async def handle_pydantic_validation(
        _request: Request, exc: PydanticValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "code": VALIDATION_ERROR,
                "message": "Dados inválidos.",
                "errors": _errors_payload(exc.errors()),
            },
        )

    @app.exception_handler(IntegrityError)
    async def handle_integrity_error(_request: Request, exc: IntegrityError) -> JSONResponse:
        diag = getattr(getattr(exc, "orig", None), "diag", None)
        constraint = getattr(diag, "constraint_name", "") or ""
        if "email" in constraint:
            return JSONResponse(
                status_code=409,
                content={
                    "code": EMAIL_ALREADY_REGISTERED,
                    "message": "E-mail já cadastrado.",
                },
            )
        if "sku" in constraint:
            return JSONResponse(
                status_code=409,
                content={"code": SKU_ALREADY_EXISTS, "message": "SKU já cadastrado."},
            )
        return JSONResponse(
            status_code=409,
            content={
                "code": "CONFLICT",
                "message": ("Não foi possível concluir a operação por conflito de dados."),
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
        messages = {
            400: (BAD_REQUEST, "Requisição inválida."),
            401: (AUTHENTICATION_REQUIRED, "Autenticação necessária."),
            403: (FORBIDDEN, "Acesso negado."),
            404: (NOT_FOUND, "Recurso não encontrado."),
            405: ("METHOD_NOT_ALLOWED", "Método não permitido."),
        }
        code, message = messages.get(exc.status_code, ("HTTP_ERROR", "Erro na requisição."))
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": code, "message": message},
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Erro inesperado ao processar requisição: %s", exc)
        return JSONResponse(
            status_code=500,
            content={"code": "INTERNAL_ERROR", "message": "Erro interno do servidor."},
        )
