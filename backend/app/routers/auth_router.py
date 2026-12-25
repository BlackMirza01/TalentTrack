from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from ..auth import create_access_token, get_current_user, verify_password
from ..config import get_settings
from ..database import get_db
from ..models import User
from ..ratelimit import AttemptLimiter
from ..schemas import TokenOut, UserOut

router = APIRouter(prefix="/api/auth", tags=["auth"])

_settings = get_settings()
_login_limiter = AttemptLimiter(_settings.login_max_failures, _settings.login_window_seconds)


@router.post("/login", response_model=TokenOut)
def login(
    request: Request,
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: Annotated[Session, Depends(get_db)],
):
    email = form.username.lower()
    client_ip = request.client.host if request.client else "unknown"
    throttle_key = f"{client_ip}:{email}"
    _login_limiter.check(throttle_key)

    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(form.password, user.hashed_password):
        _login_limiter.record(throttle_key)
        raise HTTPException(status_code=401, detail="Bad email or password")

    _login_limiter.reset(throttle_key)
    token = create_access_token(user)
    return TokenOut(
        access_token=token,
        role=user.role,
        full_name=user.full_name,
        email=user.email,
    )


@router.get("/me", response_model=UserOut)
def me(user: Annotated[User, Depends(get_current_user)]):
    return user
