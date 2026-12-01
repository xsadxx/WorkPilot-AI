from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_current_workspace
from app.core.config import get_settings
from app.core.security import create_token, decode_token, hash_password, verify_password
from app.db.session import get_db
from app.models import User, Workspace, WorkspaceMember
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    PasswordChangeRequest,
    ProfileUpdateRequest,
    RefreshRequest,
    RegisterRequest,
    UserResponse,
    WorkspaceResponse,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def build_auth_response(user: User, workspace: Workspace, role: str) -> AuthResponse:
    settings = get_settings()
    return AuthResponse(
        access_token=create_token(user.id, "access", settings.access_token_expire_minutes),
        refresh_token=create_token(user.id, "refresh", settings.refresh_token_expire_days * 24 * 60),
        expires_in=settings.access_token_expire_minutes * 60,
        user=UserResponse.model_validate(user),
        workspace=WorkspaceResponse(id=workspace.id, name=workspace.name, role=role, created_at=workspace.created_at),
    )


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> AuthResponse:
    if db.scalar(select(User).where(User.email == payload.email)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="该邮箱已注册")
    user = User(email=payload.email, password_hash=hash_password(payload.password), display_name=payload.display_name)
    workspace = Workspace(name=f"{payload.display_name} 的工作空间")
    db.add_all([user, workspace])
    db.flush()
    membership = WorkspaceMember(user_id=user.id, workspace_id=workspace.id, role="owner")
    db.add(membership)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="该邮箱已注册") from None
    db.refresh(user)
    db.refresh(workspace)
    return build_auth_response(user, workspace, membership.role)


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> AuthResponse:
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="邮箱或密码错误")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="账户已停用")
    membership = db.scalar(select(WorkspaceMember).where(WorkspaceMember.user_id == user.id).order_by(WorkspaceMember.created_at))
    if membership is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="账户没有可用工作空间")
    workspace = db.get(Workspace, membership.workspace_id)
    if workspace is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="工作空间不存在")
    return build_auth_response(user, workspace, membership.role)


@router.post("/refresh", response_model=AuthResponse)
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)) -> AuthResponse:
    try:
        user_id = decode_token(payload.refresh_token, "refresh")
    except ValueError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh Token 无效或已过期") from None
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户不存在或已停用")
    membership = db.scalar(select(WorkspaceMember).where(WorkspaceMember.user_id == user.id).order_by(WorkspaceMember.created_at))
    if membership is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="账户没有可用工作空间")
    workspace = db.get(Workspace, membership.workspace_id)
    if workspace is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="工作空间不存在")
    return build_auth_response(user, workspace, membership.role)


@router.get("/me", response_model=UserResponse)
def me(user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(user)


@router.get("/workspace", response_model=WorkspaceResponse)
def current_workspace(current: tuple[Workspace, WorkspaceMember] = Depends(get_current_workspace)) -> WorkspaceResponse:
    workspace, membership = current
    return WorkspaceResponse(id=workspace.id, name=workspace.name, role=membership.role, created_at=workspace.created_at)


@router.patch("/me", response_model=UserResponse)
def update_profile(payload: ProfileUpdateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> UserResponse:
    user.display_name = payload.display_name
    db.commit()
    db.refresh(user)
    return UserResponse.model_validate(user)


@router.post("/password")
def change_password(payload: PasswordChangeRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, str]:
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="当前密码错误")
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"message": "密码修改成功，请重新登录"}


@router.post("/logout")
def logout(user: User = Depends(get_current_user)) -> dict[str, str]:
    return {"message": "已退出登录"}
