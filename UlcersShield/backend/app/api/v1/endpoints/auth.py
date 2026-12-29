from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.schemas import LoginRequest, TokenResponse, UserCreate, UserRead
from backend.app.security import AuthService, create_access_token, require_min_role
from backend.app.models import User
from backend.app.services.log_service import write_log

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = AuthService().authenticate(db, payload.email, payload.password)
    if user is None:
        write_log(db, source="backend", level="WARNING", message="Failed login", context={"email": payload.email})
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    write_log(db, source="backend", level="INFO", message="User login", user_id=user.id)
    db.commit()
    return TokenResponse(access_token=create_access_token(user.id, user.role), user=UserRead.model_validate(user))


@router.post("/users", response_model=UserRead)
def create_user(payload: UserCreate, db: Session = Depends(get_db), current: User = Depends(require_min_role("administrator"))) -> User:
    user = AuthService().create_user(db, payload.email, payload.password, payload.role.value)
    write_log(db, source="backend", level="INFO", message="User created", context={"email": payload.email, "role": payload.role.value}, user_id=current.id)
    db.commit()
    db.refresh(user)
    return user


@router.get("/me", response_model=UserRead)
def me(current: User = Depends(require_min_role("viewer"))) -> User:
    return current
