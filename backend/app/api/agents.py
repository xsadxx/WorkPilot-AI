import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_current_workspace
from app.db.session import get_db
from app.models import Agent, AgentConversation, AgentExecution, AgentMessage, AgentVersion, ModelConfig, ToolExecutionLog, User, Workspace, WorkspaceMember
from app.schemas.agent import AgentConversationCreate, AgentConversationDetailResponse, AgentConversationResponse, AgentCreate, AgentExecutionRequest, AgentExecutionResponse, AgentMessageCreate, AgentMessageResponse, AgentResponse, AgentUpdate, ToolResponse
from app.services.model_service import stream_chat
from app.tools.registry import detect_builtin_request, execute_tool, list_tools, lookup_weather

router = APIRouter(prefix="/agents", tags=["agents"])
tools_router = APIRouter(prefix="/tools", tags=["tools"])


def agent_response(agent: Agent, db: Session) -> AgentResponse:
    version = db.scalar(select(func.max(AgentVersion.version)).where(AgentVersion.agent_id == agent.id)) or 1
    return AgentResponse(id=agent.id, name=agent.name, description=agent.description, system_prompt=agent.system_prompt, model_config_id=agent.model_config_id, tools=json.loads(agent.tools_json or "[]"), is_enabled=bool(agent.is_enabled), version=version, created_at=agent.created_at, updated_at=agent.updated_at)


def validate_tools(tool_names: list[str]) -> None:
    available = {item["name"] for item in list_tools()}
    unknown = set(tool_names) - available
    if unknown:
        raise HTTPException(status_code=400, detail=f"未注册工具：{', '.join(sorted(unknown))}")


def get_agent(agent_id: str, workspace: Workspace, db: Session) -> Agent:
    agent = db.scalar(select(Agent).where(Agent.id == agent_id, Agent.workspace_id == workspace.id))
    if agent is None:
        raise HTTPException(status_code=404, detail="智能体不存在")
    return agent


def execution_response(execution: AgentExecution) -> AgentExecutionResponse:
    return AgentExecutionResponse(id=execution.id, agent_id=execution.agent_id, status=execution.status, input_text=execution.input_text, output_text=execution.output_text, error_message=execution.error_message, token_count=execution.token_count, started_at=execution.started_at, completed_at=execution.completed_at)


def conversation_response(conversation: AgentConversation) -> AgentConversationResponse:
    return AgentConversationResponse(id=conversation.id, agent_id=conversation.agent_id, title=conversation.title, created_at=conversation.created_at, updated_at=conversation.updated_at)


def get_conversation(conversation_id: str, agent: Agent, workspace: Workspace, user: User, db: Session) -> AgentConversation:
    conversation = db.scalar(select(AgentConversation).where(AgentConversation.id == conversation_id, AgentConversation.agent_id == agent.id, AgentConversation.workspace_id == workspace.id, AgentConversation.user_id == user.id))
    if conversation is None:
        raise HTTPException(status_code=404, detail="智能体对话不存在")
    return conversation


def agent_model(agent: Agent, workspace: Workspace, db: Session) -> ModelConfig:
    config = db.scalar(select(ModelConfig).where(ModelConfig.id == agent.model_config_id, ModelConfig.workspace_id == workspace.id, ModelConfig.is_enabled == 1)) if agent.model_config_id else db.scalar(select(ModelConfig).where(ModelConfig.workspace_id == workspace.id, ModelConfig.is_default == 1, ModelConfig.is_enabled == 1))
    if config is None:
        raise HTTPException(status_code=503, detail="请先为智能体配置并启用模型")
    return config


def format_builtin_result(tool_name: str, result: object) -> str:
    if tool_name == "time_query":
        data = result if isinstance(result, dict) else {}
        return f"北京时间：{data.get('formatted_time', '未知')}\n时区：{data.get('timezone', 'Asia/Shanghai')}"
    if tool_name == "weather_lookup":
        data = result if isinstance(result, dict) else {}
        return (
            f"{data.get('location', '未知地点')}实时天气：{data.get('condition', '未知')}，"
            f"温度 {data.get('temperature', '未知')}{data.get('temperature_unit', '°C')}，"
            f"湿度 {data.get('humidity', '未知')}{data.get('humidity_unit', '')}，"
            f"风速 {data.get('wind_speed', '未知')} {data.get('wind_speed_unit', 'km/h')}。\n"
            f"数据时间：{data.get('observed_at', '未知')}（{data.get('source', '天气服务')}）"
        )
    if tool_name == "weather_nationwide" and isinstance(result, dict):
        rows = [f"{item.get('region', item.get('city', '未知'))}：{item.get('condition', '未知')}，{item.get('temperature', '未知')}°C" for item in result.get('cities', []) if "error" not in item]
        return f"全国实时天气已获取：{result.get('successful', 0)}/{result.get('count', 0)} 个省级区域成功。\n" + "\n".join(rows)
    return json.dumps(result, ensure_ascii=False)


@tools_router.get("", response_model=list[ToolResponse])
def get_tools() -> list[ToolResponse]:
    return [ToolResponse(**item) for item in list_tools()]


@router.get("", response_model=list[AgentResponse])
def list_agents(current: tuple[Workspace, WorkspaceMember] = Depends(get_current_workspace), db: Session = Depends(get_db)) -> list[AgentResponse]:
    agents = db.scalars(select(Agent).where(Agent.workspace_id == current[0].id).order_by(Agent.updated_at.desc())).all()
    return [agent_response(agent, db) for agent in agents]


@router.post("", response_model=AgentResponse, status_code=status.HTTP_201_CREATED)
def create_agent(payload: AgentCreate, current: tuple[Workspace, WorkspaceMember] = Depends(get_current_workspace), user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> AgentResponse:
    workspace, _ = current
    validate_tools(payload.tools)
    if payload.model_config_id and db.scalar(select(ModelConfig).where(ModelConfig.id == payload.model_config_id, ModelConfig.workspace_id == workspace.id)) is None:
        raise HTTPException(status_code=400, detail="模型配置不存在或不属于当前 Workspace")
    agent = Agent(workspace_id=workspace.id, user_id=user.id, name=payload.name, description=payload.description, system_prompt=payload.system_prompt, model_config_id=payload.model_config_id, tools_json=json.dumps(payload.tools, ensure_ascii=False), is_enabled=1 if payload.is_enabled else 0)
    db.add(agent); db.flush()
    db.add(AgentVersion(agent_id=agent.id, workspace_id=workspace.id, version=1, config_json=json.dumps(payload.model_dump(), ensure_ascii=False)))
    db.commit(); db.refresh(agent)
    return agent_response(agent, db)


@router.get("/{agent_id}", response_model=AgentResponse)
def get_agent_detail(agent_id: str, current: tuple[Workspace, WorkspaceMember] = Depends(get_current_workspace), db: Session = Depends(get_db)) -> AgentResponse:
    return agent_response(get_agent(agent_id, current[0], db), db)


@router.patch("/{agent_id}", response_model=AgentResponse)
def update_agent(agent_id: str, payload: AgentUpdate, current: tuple[Workspace, WorkspaceMember] = Depends(get_current_workspace), db: Session = Depends(get_db)) -> AgentResponse:
    workspace, _ = current; agent = get_agent(agent_id, workspace, db); validate_tools(payload.tools)
    if payload.model_config_id and db.scalar(select(ModelConfig).where(ModelConfig.id == payload.model_config_id, ModelConfig.workspace_id == workspace.id)) is None:
        raise HTTPException(status_code=400, detail="模型配置不存在或不属于当前 Workspace")
    version = (db.scalar(select(func.max(AgentVersion.version)).where(AgentVersion.agent_id == agent.id)) or 0) + 1
    agent.name = payload.name; agent.description = payload.description; agent.system_prompt = payload.system_prompt; agent.model_config_id = payload.model_config_id; agent.tools_json = json.dumps(payload.tools, ensure_ascii=False); agent.is_enabled = 1 if payload.is_enabled else 0; agent.updated_at = datetime.now(timezone.utc)
    db.add(AgentVersion(agent_id=agent.id, workspace_id=workspace.id, version=version, config_json=json.dumps(payload.model_dump(), ensure_ascii=False)))
    db.commit(); db.refresh(agent)
    return agent_response(agent, db)


@router.delete("/{agent_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_agent(agent_id: str, current: tuple[Workspace, WorkspaceMember] = Depends(get_current_workspace), db: Session = Depends(get_db)) -> None:
    agent = get_agent(agent_id, current[0], db); db.delete(agent); db.commit()


@router.get("/{agent_id}/executions", response_model=list[AgentExecutionResponse])
def list_executions(agent_id: str, current: tuple[Workspace, WorkspaceMember] = Depends(get_current_workspace), db: Session = Depends(get_db)) -> list[AgentExecutionResponse]:
    agent = get_agent(agent_id, current[0], db)
    return [execution_response(item) for item in db.scalars(select(AgentExecution).where(AgentExecution.agent_id == agent.id).order_by(AgentExecution.started_at.desc())).all()]


@router.get("/{agent_id}/conversations", response_model=list[AgentConversationResponse])
def list_agent_conversations(agent_id: str, current: tuple[Workspace, WorkspaceMember] = Depends(get_current_workspace), user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[AgentConversationResponse]:
    agent = get_agent(agent_id, current[0], db)
    return [conversation_response(item) for item in db.scalars(select(AgentConversation).where(AgentConversation.agent_id == agent.id, AgentConversation.user_id == user.id).order_by(AgentConversation.updated_at.desc())).all()]


@router.post("/{agent_id}/conversations", response_model=AgentConversationResponse, status_code=status.HTTP_201_CREATED)
def create_agent_conversation(agent_id: str, payload: AgentConversationCreate, current: tuple[Workspace, WorkspaceMember] = Depends(get_current_workspace), user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> AgentConversationResponse:
    agent = get_agent(agent_id, current[0], db)
    conversation = AgentConversation(agent_id=agent.id, workspace_id=current[0].id, user_id=user.id, title=payload.title)
    db.add(conversation); db.commit(); db.refresh(conversation)
    return conversation_response(conversation)


@router.get("/{agent_id}/conversations/{conversation_id}", response_model=AgentConversationDetailResponse)
def get_agent_conversation(agent_id: str, conversation_id: str, current: tuple[Workspace, WorkspaceMember] = Depends(get_current_workspace), user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> AgentConversationDetailResponse:
    conversation = get_conversation(conversation_id, get_agent(agent_id, current[0], db), current[0], user, db)
    return AgentConversationDetailResponse(**conversation_response(conversation).model_dump(), messages=[AgentMessageResponse(id=item.id, role=item.role, content=item.content, token_count=item.token_count, created_at=item.created_at) for item in conversation.messages])


@router.post("/{agent_id}/conversations/{conversation_id}/messages/stream")
def stream_agent_message(agent_id: str, conversation_id: str, payload: AgentMessageCreate, current: tuple[Workspace, WorkspaceMember] = Depends(get_current_workspace), user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> StreamingResponse:
    workspace, _ = current; agent = get_agent(agent_id, workspace, db)
    if not agent.is_enabled:
        raise HTTPException(status_code=400, detail="智能体已停用")
    conversation = get_conversation(conversation_id, agent, workspace, user, db)
    allowed_tools = set(json.loads(agent.tools_json or "[]"))
    builtin_request = detect_builtin_request(payload.content, allowed_tools)
    config = agent_model(agent, workspace, db) if builtin_request is None else None
    db.add(AgentMessage(workspace_id=workspace.id, conversation_id=conversation.id, role="user", content=payload.content))
    if conversation.title == "新对话": conversation.title = payload.content.strip().replace("\n", " ")[:32] or "新对话"
    conversation.updated_at = datetime.now(timezone.utc); db.commit()
    history = db.scalars(select(AgentMessage).where(AgentMessage.conversation_id == conversation.id).order_by(AgentMessage.created_at)).all()
    messages = [{"role": "system", "content": agent.system_prompt}] + [{"role": item.role, "content": item.content} for item in history]

    def events() -> Generator[str, None, None]:
        parts: list[str] = []; token_count: int | None = None
        try:
            yield f"data: {json.dumps({'type': 'start', 'conversation_id': conversation.id}, ensure_ascii=False)}\n\n"
            if builtin_request is not None:
                tool_name, arguments = builtin_request
                result = lookup_weather(arguments) if tool_name == "weather_lookup" else execute_tool(tool_name, arguments)
                parts.append(format_builtin_result(tool_name, result))
                yield f"data: {json.dumps({'type': 'delta', 'content': parts[-1]}, ensure_ascii=False)}\n\n"
            else:
                for delta, usage in stream_chat(config, messages):
                    if delta: parts.append(delta); yield f"data: {json.dumps({'type': 'delta', 'content': delta}, ensure_ascii=False)}\n\n"
                    if usage is not None: token_count = usage
            content = "".join(parts)
            if content:
                db.add(AgentMessage(workspace_id=workspace.id, conversation_id=conversation.id, role="assistant", content=content, token_count=token_count)); conversation.updated_at = datetime.now(timezone.utc); db.commit()
            yield f"data: {json.dumps({'type': 'done', 'token_count': token_count}, ensure_ascii=False)}\n\n"
        except Exception as exc:
            db.rollback(); yield f"data: {json.dumps({'type': 'error', 'message': f'模型调用失败：{exc}'}, ensure_ascii=False)}\n\n"
    return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.post("/{agent_id}/execute", response_model=AgentExecutionResponse)
def execute_agent(agent_id: str, payload: AgentExecutionRequest, current: tuple[Workspace, WorkspaceMember] = Depends(get_current_workspace), user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> AgentExecutionResponse:
    workspace, _ = current; agent = get_agent(agent_id, workspace, db)
    if not agent.is_enabled: raise HTTPException(status_code=400, detail="智能体已停用")
    allowed_tools = set(json.loads(agent.tools_json or "[]"))
    execution = AgentExecution(agent_id=agent.id, workspace_id=workspace.id, user_id=user.id, input_text=payload.input_text, status="running")
    db.add(execution); db.commit(); db.refresh(execution)
    try:
        if payload.tool_name:
            if payload.tool_name not in allowed_tools: raise HTTPException(status_code=400, detail="该工具未绑定到当前智能体")
            result = execute_tool(payload.tool_name, payload.tool_arguments)
            db.add(ToolExecutionLog(execution_id=execution.id, workspace_id=workspace.id, tool_name=payload.tool_name, arguments_json=json.dumps(payload.tool_arguments, ensure_ascii=False), result_json=json.dumps(result, ensure_ascii=False), status="success"))
            execution.output_text = json.dumps(result, ensure_ascii=False); execution.status = "success"; execution.completed_at = datetime.now(timezone.utc); db.commit(); return execution_response(execution)
        config = db.scalar(select(ModelConfig).where(ModelConfig.id == agent.model_config_id, ModelConfig.workspace_id == workspace.id, ModelConfig.is_enabled == 1)) if agent.model_config_id else db.scalar(select(ModelConfig).where(ModelConfig.workspace_id == workspace.id, ModelConfig.is_default == 1, ModelConfig.is_enabled == 1))
        if config is None: raise HTTPException(status_code=503, detail="请先为智能体配置并启用模型")
        parts: list[str] = []; token_count = None
        for delta, usage in stream_chat(config, [{"role": "system", "content": agent.system_prompt}, {"role": "user", "content": payload.input_text}]):
            if delta: parts.append(delta)
            if usage is not None: token_count = usage
        execution.output_text = "".join(parts); execution.token_count = token_count; execution.status = "success"; execution.completed_at = datetime.now(timezone.utc); db.commit(); return execution_response(execution)
    except HTTPException as exc:
        execution.status = "failed"; execution.error_message = str(exc.detail); execution.completed_at = datetime.now(timezone.utc); db.commit(); raise
    except Exception as exc:
        execution.status = "failed"; execution.error_message = str(exc); execution.completed_at = datetime.now(timezone.utc); db.commit()
        if isinstance(exc, ValueError):
            raise HTTPException(status_code=400, detail=str(exc))
        return execution_response(execution)
