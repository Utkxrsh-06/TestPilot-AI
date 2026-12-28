from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, Field, HttpUrl, model_validator


class Navigate(BaseModel):
    action: Literal['navigate']
    url: HttpUrl


class Click(BaseModel):
    action: Literal['click']
    role: str
    name: str


class Fill(BaseModel):
    action: Literal['fill']
    label: str
    value: str


class AssertVisible(BaseModel):
    action: Literal['assert_visible']
    role: str
    name: str


Step = Annotated[Navigate | Click | Fill | AssertVisible, Field(discriminator='action')]


class TestSpec(BaseModel):
    __test__ = False
    name: str = Field(min_length=1, max_length=200)
    steps: list[Step] = Field(min_length=1, max_length=50)

    @model_validator(mode='after')
    def validate_sequence(self):
        if not isinstance(self.steps[0], Navigate):
            raise ValueError('The first step must navigate to a page')
        if not any(isinstance(step, AssertVisible) for step in self.steps):
            raise ValueError('At least one assertion is required')
        return self


class Status(StrEnum):
    PASSED = 'PASSED'
    FAILED = 'FAILED'
    ERROR = 'ERROR'


class RunResult(BaseModel):
    name: str
    status: Status
    duration_ms: int
    message: str | None = None
    screenshot: str | None = None
    console_errors: list[str] = Field(default_factory=list)
