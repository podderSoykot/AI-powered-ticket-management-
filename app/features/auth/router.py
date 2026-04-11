from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, get_password_hash, verify_password
from app.db.session import get_db
from app.features.auth.schemas import LoginRequest, RegisterRequest, TokenResponse
from app.features.users.model import User

router = APIRouter(prefix="/auth", tags=["auth"])

_STAFF_ROLES = frozenset({"admin", "agent"})


async def _authenticate_staff(email: str, password: str, db: AsyncSession) -> User:
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not verify_password(password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid password")
    if user.role not in _STAFF_ROLES:
        raise HTTPException(
            status_code=403,
            detail="This account is not authorized for staff login. Use /auth/login for passenger accounts.",
        )
    return user


@router.post("/register", response_model=TokenResponse)
async def register(payload: RegisterRequest, db: AsyncSession = Depends(get_db)):
    existing = await db.execute(select(User).where(User.email == payload.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(
        email=payload.email,
        full_name=payload.full_name,
        role="customer",
        hashed_password=get_password_hash(payload.password),
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    token = create_access_token(str(user.id))
    return TokenResponse(access_token=token)


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == payload.email))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid password")

    token = create_access_token(str(user.id))
    return TokenResponse(access_token=token)


@router.post(
    "/staff/login",
    response_model=TokenResponse,
    summary="Staff login (admin or agent)",
    description="Same credentials as /login but only **admin** or **agent** accounts receive a token; customers get 403.",
)
async def staff_login(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    user = await _authenticate_staff(str(payload.email), payload.password, db)
    return TokenResponse(access_token=create_access_token(str(user.id)))


@router.post(
    "/admin/login",
    response_model=TokenResponse,
    summary="Admin portal login (alias)",
    description="Same behavior as **POST /auth/staff/login** — accepts **admin** or **agent** accounts only.",
)
async def admin_login(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    user = await _authenticate_staff(str(payload.email), payload.password, db)
    return TokenResponse(access_token=create_access_token(str(user.id)))


@router.post(
    "/staff/token",
    response_model=TokenResponse,
    summary="Staff OAuth2 token (admin or agent)",
    description="OAuth2 password form (`username` = email). Use in Swagger for staff-only flows.",
)
async def staff_token_login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    user = await _authenticate_staff(form_data.username, form_data.password, db)
    return TokenResponse(access_token=create_access_token(str(user.id)))


@router.post(
    "/admin/token",
    response_model=TokenResponse,
    summary="Admin portal OAuth2 token (alias)",
    description="Same as **POST /auth/staff/token**.",
)
async def admin_token_login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    user = await _authenticate_staff(form_data.username, form_data.password, db)
    return TokenResponse(access_token=create_access_token(str(user.id)))


@router.post("/token", response_model=TokenResponse)
async def token_login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.email == form_data.username))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid password")

    token = create_access_token(str(user.id))
    return TokenResponse(access_token=token)
