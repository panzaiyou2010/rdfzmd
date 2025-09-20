from typing import Generic, TypeVar, Optional
from pydantic import BaseModel, Field, ConfigDict

T = TypeVar("T")

def _to_camel(s: str) -> str:
    return ''.join(word.capitalize() if i else word for i, word in enumerate(s.split('_')))

class CamelModel(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        alias_generator=_to_camel,
        from_attributes=True,
        extra='ignore'
    )

class ApiResponse(CamelModel, Generic[T]):
    code: int = 0
    message: str = "OK"
    data: Optional[T] = None

class Pagination(CamelModel):
    page: int
    limit: int
    total: int
    total_pages: int = Field(..., alias="totalPages")

class ListResponse(CamelModel):
    items: list
    pagination: Pagination
