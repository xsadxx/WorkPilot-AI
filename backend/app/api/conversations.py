import json
from collections.abc import Generator
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_current_workspace
from app.db.session import get_db
from app.models import Conversation, Message, ModelConfig, User, Workspace, WorkspaceMember
from app.schemas.ai import ConversationCreate, ConversationDetailResponse, ConversationResponse, MessageCreate, MessageResponse
from app.services.model_service import stream_chat

router = APIRouter(prefix="/conversations", tags=["conversations"])


def conversation_response(conversation: Conversation) -> ConversationResponse:
    return ConversationResponse(id=conversation.id, title=conversation.title, model_config_id=conversation.model_config_id, created_at=conversation.created_at, updated_at=conversation.updated_at)


def get_owned_conversation(conversation_id: str, workspace: Workspace, user: User, db: Session) -> Conversation:
    conversation = db.scalar(select(Conversation).where(Conversation.id == conversation_id, Conversation.workspace_id == workspace.id, Conversation.user_id == user.id))
    if conversation is None:
        raise HTTPException(status_code=404, detail="对话不存在")
    return conversation


@router.get("", response_model=list[ConversationResponse])
def list_conversations(current: tuple[Workspace, WorkspaceMember] = Depends(get_current_workspace), user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[ConversationResponse]:
    workspace, _ = current
    conversations = db.scalars(select(Conversation).where(Conversation.workspace_id == workspace.id, Conversation.user_id == user.id).order_by(Conversation.updated_at.desc())).all()
    return [conversation_response(item) for item in conversations]


@router.post("", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
def create_conversation(payload: ConversationCreate, current: tuple[Workspace, WorkspaceMember] = Depends(get_current_workspace), user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> ConversationResponse:
    workspace, _ = current
    config_id = payload.model_config_id
    if config_id:
        config = db.scalar(select(ModelConfig).where(ModelConfig.id == config_id, ModelConfig.workspace_id == workspace.id, ModelConfig.is_enabled == 1))
        if config is None:
            raise HTTPException(status_code=400, detail="模型配置不存在或未启用")
    conversation = Conversation(workspace_id=workspace.id, user_id=user.id, title=payload.title, model_config_id=config_id)
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return conversation_response(conversation)


@router.get("/{conversation_id}", response_model=ConversationDetailResponse)
def get_conversation(conversation_id: str, current: tuple[Workspace, WorkspaceMember] = Depends(get_current_workspace), user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> ConversationDetailResponse:
    conversation = get_owned_conversation(conversation_id, current[0], user, db)
    return ConversationDetailResponse(**conversation_response(conversation).model_dump(), messages=[MessageResponse(id=item.id, role=item.role, content=item.content, token_count=item.token_count, created_at=item.created_at) for item in conversation.messages])


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(conversation_id: str, current: tuple[Workspace, WorkspaceMember] = Depends(get_current_workspace), user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> None:
    conversation = get_owned_conversation(conversation_id, current[0], user, db)
    db.delete(conversation)
    db.commit()


@router.post("/{conversation_id}/messages/stream")
def stream_message(conversation_id: str, payload: MessageCreate, current: tuple[Workspace, WorkspaceMember] = Depends(get_current_workspace), user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> StreamingResponse:
    workspace, _ = current
    conversation = get_owned_conversation(conversation_id, workspace, user, db)
    config = db.scalar(select(ModelConfig).where(ModelConfig.id == conversation.model_config_id, ModelConfig.workspace_id == workspace.id, ModelConfig.is_enabled == 1)) if conversation.model_config_id else db.scalar(select(ModelConfig).where(ModelConfig.workspace_id == workspace.id, ModelConfig.is_default == 1, ModelConfig.is_enabled == 1))
    if config is None:
        raise HTTPException(status_code=503, detail="请先在模型中心配置并启用一个默认模型")
    user_message = Message(workspace_id=workspace.id, conversation_id=conversation.id, role="user", content=payload.content)
    db.add(user_message)
    # Auto-generate conversation title from first user message
    if conversation.title == "新对话":
        conversation.title = payload.content.strip().replace("\n", " ")[:32] or "新对话"
    db.commit()
    history = db.scalars(select(Message).where(Message.conversation_id == conversation.id).order_by(Message.created_at)).all()
    model_messages = [{"role": item.role, "content": item.content} for item in history]

    def events() -> Generator[str, None, None]:
        assistant_parts: list[str] = []
        completion_tokens: int | None = None
        try:
            yield f"data: {json.dumps({'type': 'start', 'conversation_id': conversation.id}, ensure_ascii=False)}\n\n"
            for delta, usage in stream_chat(config, model_messages):
                if delta:
                    assistant_parts.append(delta)
                    yield f"data: {json.dumps({'type': 'delta', 'content': delta}, ensure_ascii=False)}\n\n"
                if usage is not None:
                    completion_tokens = usage
            content = "".join(assistant_parts)
            if content:
                db.add(Message(workspace_id=workspace.id, conversation_id=conversation.id, role="assistant", content=content, token_count=completion_tokens))
                conversation.updated_at = datetime.now(timezone.utc)
                db.commit()
            yield f"data: {json.dumps({'type': 'done', 'token_count': completion_tokens}, ensure_ascii=False)}\n\n"
        except Exception as exc:
            db.rollback()
            yield f"data: {json.dumps({'type': 'error', 'message': f'模型调用失败：{exc}'}, ensure_ascii=False)}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
