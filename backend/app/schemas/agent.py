from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AgentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)
    system_prompt: str = Field(default="你是一个可靠的个人工作助手。", min_length=1, max_length=20_000)
    model_config_id: str | None = None
    tools: list[str] = Field(default_factory=list, max_length=10)
    is_enabled: bool = True


class AgentUpdate(AgentCreate):
    pass


class AgentResponse(BaseModel):
    id: str
    name: str
    description: str
    system_prompt: str
    model_config_id: str | None
    tools: list[str]
    is_enabled: bool
    version: int
    created_at: datetime
    updated_at: datetime


class AgentExecutionRequest(BaseModel):
    input_text: str = Field(min_length=1, max_length=20_000)
    tool_name: str | None = None
    tool_arguments: dict = Field(default_factory=dict)


class AgentExecutionResponse(BaseModel):
    id: str
    agent_id: str
    status: str
    input_text: str
    output_text: str | None
    error_message: str | None
    token_count: int | None
    started_at: datetime
    completed_at: datetime | None


class ToolResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    
    name: str
    description: str
    parameters: dict = Field(alias="schema")


class AgentConversationCreate(BaseModel):
    title: str = Field(default="新对话", min_length=1, max_length=200)


class AgentMessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=100_000)


class AgentMessageResponse(BaseModel):
    id: str
    role: str
    content: str
    token_count: int | None
    created_at: datetime


class AgentConversationResponse(BaseModel):
    id: str
    agent_id: str
    title: str
    created_at: datetime
    updated_at: datetime


class AgentConversationDetailResponse(AgentConversationResponse):
    messages: list[AgentMessageResponse]
