"""Defense in depth for JSON. Source queries and AI tools enforce scope first."""
import json
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

SENSITIVE = {"arm_group", "arm_groups", "arm_assignment", "treatment_group", "randomization_code",
             "actual_treatment", "unblinded_by", "unblinded_reason", "unblind_history"}


def redact_blinded(value):
    if isinstance(value, list):
        return [redact_blinded(x) for x in value]
    if isinstance(value, dict):
        return {k: redact_blinded(v) for k, v in value.items()
                if k not in SENSITIVE and not k.startswith(("unblind_", "blind_break_", "treatment_assignment"))}
    return value


class AuthenticatedBlindingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        scope = getattr(request.state, "access_scope", None)
        if getattr(request.state, "study_blinding_checked", False):
            return response
        # For mixed-study responses, require explicit access to every included study.
        if scope is None or scope.studies.issubset(scope.unblinded_studies):
            return response
        if not response.headers.get("content-type", "").startswith("application/json"):
            return response
        raw = b"".join([chunk async for chunk in response.body_iterator])
        data = json.loads(raw)
        return JSONResponse(redact_blinded(data), status_code=response.status_code,
                            headers={k: v for k, v in response.headers.items() if k.lower() not in ("content-length", "content-type")})
