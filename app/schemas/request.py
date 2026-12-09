
from pydantic import BaseModel, ConfigDict, Field


class PromptRequest(BaseModel):
    prompt: str = Field(
        min_length=1,
        max_length=4000,
        description="Текст запроса к Gemini",
        examples=["Расскажи, что такое FastAPI"],
    )


class PromptResponse(BaseModel):
    answer: str


class RequestOut(BaseModel):
    id: int
    prompt: str
    response: str

    model_config = ConfigDict(from_attributes=True)


class RequestsList(BaseModel):
    requests: list[RequestOut]
