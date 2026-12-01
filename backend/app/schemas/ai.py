from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ModelConfigCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    provider: str = Field(default="openai-compatible", max_length=64)
    model_name: str = Field(min_length=1, max_length=160)
    base_url: str = Field(default="https://api.openai.com/v1", max_length=500)
    api_key: str = Field(min_length=1, max_length=500)
    is_default: bool = True


class ModelConfigResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    provider: str
    model_name: str
    base_url: str
    api_key_masked: str
    is_default: bool
    is_enabled: bool
    created_at: datetime


class ConversationCreate(BaseModel):
    title: str = Field(default="新对话", min_length=1, max_length=200)
    model_config_id: str | None = None


class ConversationResponse(BaseModel):
    id: str
    title: str
    model_config_id: str | None
    created_at: datetime
    updated_at: datetime


class MessageResponse(BaseModel):
    id: str
    role: str
    content: str
    token_count: int | None
    created_at: datetime


class ConversationDetailResponse(ConversationResponse):
    messages: list[MessageResponse]


class MessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=100_000)
