from collections.abc import Mapping
from typing import Any, NewType, Protocol

__all__ = [
    'ConnectionProto',
    'ContentType',
    'HTTPClientProto',
    'ResponseType',
]


ContentType = NewType('ContentType', Mapping[str, Any])


class ResponseType(Protocol):
    status_code: int
    content: ContentType


class HTTPClientProto(Protocol):
    """A type checking protocol for the HTTP client argument for AsyncClient"""
    async def request(self) -> ResponseType:
        ...


class ConnectionProto(Protocol):
    """A type checking procol for connection object to avoid circular import"""
    async def call(self,
                   path: str,
                   data: Mapping[str, Any] = None,
                   method: str = 'GET') -> tuple[ResponseType, ContentType]:
        ...
