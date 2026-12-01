from pydantic import BaseModel, ConfigDict, Field


class GenerateTaskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prompt: str = Field(min_length=5, max_length=2000)


class GenerateTaskResponse(BaseModel):
    title: str
    description: str
    category_slug: str
    category_id: int | None = None
    estimated_budget: int
    checklist: list[str]
    provider: str
