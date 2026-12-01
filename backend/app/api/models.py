from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_workspace
from app.core.secrets import encrypt_secret, mask_secret
from app.db.session import get_db
from app.models import ModelConfig, Workspace, WorkspaceMember
from app.schemas.ai import ModelConfigCreate, ModelConfigResponse

router = APIRouter(prefix="/models", tags=["models"])


def response(config: ModelConfig) -> ModelConfigResponse:
    from app.core.secrets import decrypt_secret

    return ModelConfigResponse(
        id=config.id,
        name=config.name,
        provider=config.provider,
        model_name=config.model_name,
        base_url=config.base_url,
        api_key_masked=mask_secret(decrypt_secret(config.api_key_encrypted)),
        is_default=bool(config.is_default),
        is_enabled=bool(config.is_enabled),
        created_at=config.created_at,
    )


@router.get("", response_model=list[ModelConfigResponse])
def list_models(current: tuple[Workspace, WorkspaceMember] = Depends(get_current_workspace), db: Session = Depends(get_db)) -> list[ModelConfigResponse]:
    workspace, _ = current
    configs = db.scalars(select(ModelConfig).where(ModelConfig.workspace_id == workspace.id).order_by(ModelConfig.created_at)).all()
    return [response(config) for config in configs]


@router.post("", response_model=ModelConfigResponse, status_code=status.HTTP_201_CREATED)
def create_model(payload: ModelConfigCreate, current: tuple[Workspace, WorkspaceMember] = Depends(get_current_workspace), db: Session = Depends(get_db)) -> ModelConfigResponse:
    workspace, _ = current
    if payload.is_default:
        db.query(ModelConfig).filter(ModelConfig.workspace_id == workspace.id).update({ModelConfig.is_default: 0}, synchronize_session=False)
    config = ModelConfig(
        workspace_id=workspace.id,
        name=payload.name,
        provider=payload.provider,
        model_name=payload.model_name,
        base_url=payload.base_url.rstrip("/"),
        api_key_encrypted=encrypt_secret(payload.api_key),
        is_default=1 if payload.is_default else 0,
        is_enabled=1,
    )
    db.add(config)
    db.commit()
    db.refresh(config)
    return response(config)


@router.delete("/{config_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_model(config_id: str, current: tuple[Workspace, WorkspaceMember] = Depends(get_current_workspace), db: Session = Depends(get_db)) -> None:
    workspace, _ = current
    config = db.scalar(select(ModelConfig).where(ModelConfig.id == config_id, ModelConfig.workspace_id == workspace.id))
    if config is None:
        raise HTTPException(status_code=404, detail="模型配置不存在")
    was_default = bool(config.is_default)
    db.delete(config)
    db.flush()
    if was_default:
        replacement = db.scalar(select(ModelConfig).where(ModelConfig.workspace_id == workspace.id, ModelConfig.is_enabled == 1).order_by(ModelConfig.created_at))
        if replacement is not None:
            replacement.is_default = 1
    db.commit()


@router.patch("/{config_id}", response_model=ModelConfigResponse)
def update_model(config_id: str, payload: dict, current: tuple[Workspace, WorkspaceMember] = Depends(get_current_workspace), db: Session = Depends(get_db)) -> ModelConfigResponse:
    workspace, _ = current
    config = db.scalar(select(ModelConfig).where(ModelConfig.id == config_id, ModelConfig.workspace_id == workspace.id))
    if config is None:
        raise HTTPException(status_code=404, detail="模型配置不存在")
    
    if "is_default" in payload and payload["is_default"]:
        db.query(ModelConfig).filter(ModelConfig.workspace_id == workspace.id).update({ModelConfig.is_default: 0}, synchronize_session=False)
    
    if "is_enabled" in payload:
        config.is_enabled = 1 if payload["is_enabled"] else 0
    if "is_default" in payload:
        config.is_default = 1 if payload["is_default"] else 0
    if "name" in payload:
        config.name = payload["name"]
    
    db.commit()
    db.refresh(config)
    return response(config)


@router.post("/{config_id}/test")
def test_model_connection(config_id: str, current: tuple[Workspace, WorkspaceMember] = Depends(get_current_workspace), db: Session = Depends(get_db)) -> dict:
    from app.core.secrets import decrypt_secret
    from openai import OpenAI
    
    workspace, _ = current
    config = db.scalar(select(ModelConfig).where(ModelConfig.id == config_id, ModelConfig.workspace_id == workspace.id))
    if config is None:
        raise HTTPException(status_code=404, detail="模型配置不存在")
    
    if not config.is_enabled:
        raise HTTPException(status_code=400, detail="模型已停用")
    
    try:
        client = OpenAI(api_key=decrypt_secret(config.api_key_encrypted), base_url=config.base_url)
        response = client.chat.completions.create(
            model=config.model_name,
            messages=[{"role": "user", "content": "Hi"}],
            max_tokens=10,
        )
        return {"ok": True, "message": "连接成功", "model": config.model_name}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"连接失败：{str(e)}")
