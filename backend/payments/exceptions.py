"""
Tratamento central de erros: toda resposta de erro da API tem o mesmo
formato {"error": {"code": ..., "message": ..., "details": ...}}, o que
facilita mostrar mensagens claras no front-end.
Detalhes internos (stack trace, resposta crua do gateway) nunca vão para
o cliente: ficam só no log.
"""

import logging

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler

from .gateways import GatewayError
from .services import CheckoutError

logger = logging.getLogger("payments")


def _error(code: str, message: str, http_status: int, details=None) -> Response:
    body = {"error": {"code": code, "message": message}}
    if details:
        body["error"]["details"] = details
    return Response(body, status=http_status)


def api_exception_handler(exc, context):
    if isinstance(exc, GatewayError):
        # Erro de credencial é problema nosso (500); o resto é o gateway (502/503).
        if exc.code in {"missing_credentials", "invalid_token", "invalid_gateway"}:
            http_status = status.HTTP_500_INTERNAL_SERVER_ERROR
            message = "O pagamento está indisponível por um problema de configuração."
            logger.error("Configuração do gateway: %s", exc)
        elif exc.code == "rate_limited":
            http_status, message = status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)
        else:
            http_status, message = status.HTTP_502_BAD_GATEWAY, str(exc)
        return _error(exc.code, message, http_status)

    if isinstance(exc, CheckoutError):
        return _error(exc.code, str(exc), exc.status_code)

    response = exception_handler(exc, context)
    if response is None:
        logger.exception("Erro inesperado na API")
        return _error("internal_error", "Erro inesperado. Tente novamente.",
                      status.HTTP_500_INTERNAL_SERVER_ERROR)

    if response.status_code == status.HTTP_400_BAD_REQUEST:
        return _error("validation_error", "Dados inválidos.", 400, details=response.data)
    detail = response.data.get("detail", "Erro") if isinstance(response.data, dict) else "Erro"
    code = getattr(detail, "code", "error")
    return _error(str(code), str(detail), response.status_code)
