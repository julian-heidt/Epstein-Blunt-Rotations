"""Reject query parameters that the matched API route does not declare.

FastAPI ignores a query parameter it does not know, so ?limit=-1 on the people
list returned everything. Routers built with StrictQueryRoute answer 422 instead,
naming each unknown parameter, before the route handler runs.
"""

from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute


def declared_query_names(dependant) -> set[str]:
    """Every query parameter name a route takes, including its sub-dependencies."""
    names = {param.alias for param in dependant.query_params}
    for sub in dependant.dependencies:
        names |= declared_query_names(sub)
    return names


class StrictQueryRoute(APIRoute):
    """An APIRoute that answers 422 to query parameters it does not declare."""

    def get_route_handler(self):
        handler = super().get_route_handler()
        allowed = declared_query_names(self.dependant)

        async def strict_handler(request):
            unknown = sorted(set(request.query_params.keys()) - allowed)
            if unknown:
                return JSONResponse(
                    status_code=422,
                    content={"detail": [_error(name) for name in unknown]},
                )
            return await handler(request)

        return strict_handler


def _error(name: str) -> dict:
    return {
        "type": "extra_forbidden",
        "loc": ["query", name],
        "msg": "Unknown query parameter. Remove it and send only the parameters this route lists.",
    }
