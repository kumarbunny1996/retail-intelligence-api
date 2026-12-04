
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictStr


class Priority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class RetailQuery(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    question: StrictStr = Field(
        min_length=5,
        max_length=500,
        description="A question about retail operations",
        examples=["Which products have low stock?"],
    )

class RetailInsight(BaseModel):

    answer: StrictStr
    priority: Priority
class RetailResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["success"]
    answer: StrictStr = Field(min_length=1)
    priority: Priority


class ValidationIssue(BaseModel):
    location: list[str | int]
    message: str
    code: str


class ErrorResponse(BaseModel):
    status: Literal["error"] = "error"
    message: str
    errors: list[ValidationIssue]
