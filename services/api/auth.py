import os
import hashlib
import html
import json
import logging
import secrets
from datetime import datetime, timedelta, timezone
from enum import Enum
from pathlib import Path
from threading import Lock
from typing import Annotated
from urllib.parse import urlencode
from uuid import uuid4

import httpx
from dotenv import load_dotenv
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from fastapi.routing import APIRoute
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.hash import bcrypt
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from tinydb import Query, TinyDB


ROOT = Path(__file__).resolve().parents[2]
auth_lock = Lock()
logger = logging.getLogger(__name__)
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)
public_router = APIRouter()
users_router = APIRouter(prefix="/users", tags=["Users"])
profiles_router = APIRouter(prefix="/profiles", tags=["Profiles"])
auth_router = APIRouter(prefix="/auth", tags=["Authentication"])


class Role(str, Enum):
    admin = "admin"
    manager = "manager"
    user = "user"


class ProfileFields(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(default="", max_length=200)
    phone: str = Field(default="", max_length=50)
    address: str = Field(default="", max_length=500)


class Profile(ProfileFields):
    id: str
    user_id: str


class ProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    name: str
    phone: str
    address: str


class MessageRead(BaseModel):
    message: str


class RegisteredUserRead(BaseModel):
    id: str
    created_at: datetime


class UserListItem(BaseModel):
    id: str
    email: EmailStr
    role: Role
    is_active: bool


class UserRead(BaseModel):
    id: str
    email: EmailStr
    is_active: bool
    role: Role
    created_at: datetime


class User(UserRead):
    hashed_password: str = Field(exclude=True)


class PasswordFields(BaseModel):
    model_config = ConfigDict(extra="forbid")
    password: str = Field(min_length=8, max_length=72)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must not exceed 72 UTF-8 bytes.")
        return value


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    password: str = Field(min_length=1)


class ForgotPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=32, max_length=200)
    new_password: str = Field(min_length=8, max_length=72)

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, value: str) -> str:
        return PasswordFields(password=value).password


class ChangePasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: str = Field(min_length=1, max_length=72)
    new_password: str = Field(min_length=8, max_length=72)

    @field_validator("current_password")
    @classmethod
    def validate_current_password(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must not exceed 72 UTF-8 bytes.")
        return value

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, value: str) -> str:
        return PasswordFields(password=value).password


class UserCreate(PasswordFields, ProfileFields):
    email: EmailStr
    role: Role = Role.user

    @field_validator("role")
    @classmethod
    def registration_role(cls, value: Role) -> Role:
        if value != Role.user:
            raise ValueError("Registration may only create the user role.")
        return value


class UserUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr | None = None
    password: str | None = None
    role: Role | None = None
    is_active: bool | None = None

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str | None) -> str | None:
        if value is not None:
            return PasswordFields(password=value).password
        return value

    @field_validator("email", "password", "role", "is_active")
    @classmethod
    def reject_null(cls, value):
        if value is None:
            raise ValueError("Update fields cannot be null; omit unchanged fields.")
        return value


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(default="", max_length=200)
    phone: str = Field(default="", max_length=50)
    address: str = Field(default="", max_length=500)


class CurrentUserRead(UserRead):
    profile: ProfileRead


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


def open_auth_database() -> TinyDB:
    path = Path(os.environ.get("AUTH_DB_PATH", str(ROOT / "data" / "auth.json")))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch(mode=0o600, exist_ok=True)
    path.chmod(0o600)
    return TinyDB(path)


def configure_auth(app) -> None:
    load_dotenv(ROOT / ".env")
    secret = os.environ.get("JWT_SECRET_KEY", "")
    if len(secret.encode("utf-8")) < 32:
        raise RuntimeError("Set JWT_SECRET_KEY to a random secret of at least 32 bytes in .env.")
    expiry = int(os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
    if expiry <= 0:
        raise RuntimeError("ACCESS_TOKEN_EXPIRE_MINUTES must be positive.")
    reset_expiry = int(os.environ.get("PASSWORD_RESET_EXPIRE_MINUTES", "30"))
    if not 15 <= reset_expiry <= 60:
        raise RuntimeError("PASSWORD_RESET_EXPIRE_MINUTES must be between 15 and 60.")
    app.state.jwt_secret = secret
    app.state.token_expiry = expiry
    app.state.password_reset_expiry = reset_expiry


def get_auth_database(request: Request):
    with auth_lock:
        yield request.app.state.auth_db


Database = Annotated[TinyDB, Depends(get_auth_database)]
BearerToken = Annotated[str | None, Depends(oauth2_scheme)]


def find_user(database: TinyDB, user_id: str) -> User:
    record = database.table("users").get(Query().id == user_id)
    if record is None:
        raise HTTPException(404, "User not found.")
    return User(**record)


def find_profile(database: TinyDB, user_id: str) -> Profile:
    record = database.table("profiles").get(Query().user_id == user_id)
    if record is None:
        raise HTTPException(404, "Profile not found.")
    return Profile(**record)


def unauthorized() -> HTTPException:
    return HTTPException(401, "Invalid or missing access token.", headers={"WWW-Authenticate": "Bearer"})


def get_current_user(request: Request, database: Database, token: BearerToken) -> User:
    if not token:
        raise unauthorized()
    try:
        payload = jwt.decode(
            token, request.app.state.jwt_secret, algorithms=["HS256"],
            options={"require_exp": True, "require_sub": True, "require_iat": True},
        )
        user_id = payload["sub"]
        if not isinstance(user_id, str) or payload.get("user_id") != user_id:
            raise unauthorized()
        user = find_user(database, user_id)
    except (JWTError, KeyError, ValueError, TypeError, HTTPException) as error:
        raise unauthorized() from error
    if not user.is_active:
        raise unauthorized()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_authentication(request: Request, database: Database, token: BearerToken):
    if (request.method, request.url.path) in {
        ("POST", "/users"), ("POST", "/auth/login"),
        ("POST", "/auth/forgot-password"), ("POST", "/auth/reset-password"),
    }:
        return
    get_current_user(request, database, token)


def require_owner_or_admin(current: User, user_id: str) -> None:
    if current.id != user_id and current.role != Role.admin:
        raise HTTPException(403, "You may only access your own user account.")


def ensure_unique_email(database: TinyDB, email: str, user_id: str | None = None) -> None:
    existing = database.table("users").get(Query().email == email)
    if existing is not None and existing["id"] != user_id:
        raise HTTPException(409, "Email is already registered.")


def create_user(database: TinyDB, payload: UserCreate) -> User:
    email = str(payload.email).lower()
    ensure_unique_email(database, email)
    user_id = uuid4().hex
    record = {
        "id": user_id, "email": email, "hashed_password": bcrypt.hash(payload.password),
        "is_active": True, "role": Role.user.value,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    profile = Profile(
        id=uuid4().hex, user_id=user_id,
        name=payload.name, phone=payload.phone, address=payload.address,
    )
    users = database.table("users")
    profiles = database.table("profiles")
    users.insert(record)
    try:
        profiles.insert(profile.model_dump())
    except Exception:
        users.remove(Query().id == user_id)
        profiles.remove(Query().user_id == user_id)
        raise
    return User(**record)


def update_user(database: TinyDB, user_id: str, payload: UserUpdate) -> User:
    find_user(database, user_id)
    changes = payload.model_dump(exclude_unset=True, mode="json")
    if "email" in changes:
        changes["email"] = changes["email"].lower()
        ensure_unique_email(database, changes["email"], user_id)
    if "password" in changes:
        changes["hashed_password"] = bcrypt.hash(changes.pop("password"))
    database.table("users").update(changes, Query().id == user_id)
    return find_user(database, user_id)


def delete_user(database: TinyDB, user_id: str) -> None:
    find_user(database, user_id)
    database.table("users").remove(Query().id == user_id)
    database.table("profiles").remove(Query().user_id == user_id)


@public_router.post("/users", response_model=RegisteredUserRead, status_code=201, tags=["Users"])
def register(payload: UserCreate, database: Database):
    return create_user(database, payload)


class LoginFormRoute(APIRoute):
    def get_route_handler(self):
        original_handler = super().get_route_handler()

        async def handler(request: Request):
            content_type = request.headers.get("content-type", "").split(";")[0].lower()
            if content_type == "application/x-www-form-urlencoded":
                form = await request.form()
                body = json.dumps({
                    "email": form.get("username", form.get("email")),
                    "password": form.get("password"),
                }).encode()
                scope = dict(request.scope)
                scope["headers"] = [
                    (key, value) for key, value in scope["headers"]
                    if key.lower() not in (b"content-type", b"content-length")
                ] + [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]

                async def receive():
                    return {"type": "http.request", "body": body, "more_body": False}

                request = Request(scope, receive)
            return await original_handler(request)

        return handler


login_router = APIRouter(route_class=LoginFormRoute)


@login_router.post(
    "/auth/login", response_model=Token, tags=["Authentication"],
    openapi_extra={"requestBody": {
        "required": True,
        "content": {
            "application/x-www-form-urlencoded": {"schema": {
                "type": "object", "required": ["username", "password"],
                "properties": {
                    "username": {"type": "string", "description": "Email address"},
                    "password": {"type": "string", "format": "password"},
                },
            }},
        },
    }},
)
async def login(payload: LoginRequest, request: Request, database: Database):
    email, password = payload.email, payload.password
    record = database.table("users").get(Query().email == email.lower())
    valid_length = 0 < len(password.encode("utf-8")) <= 72
    if record is None or not valid_length or not bcrypt.verify(password, record["hashed_password"]):
        raise unauthorized()
    user = User(**record)
    if not user.is_active:
        raise unauthorized()
    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {"sub": user.id, "user_id": user.id, "iat": now,
         "exp": now + timedelta(minutes=request.app.state.token_expiry)},
        request.app.state.jwt_secret, algorithm="HS256",
    )
    return Token(access_token=token)


public_router.include_router(login_router)


def deliver_password_reset_email(database: TinyDB, user_id: str, email: str, token: str) -> None:
    token_id = hashlib.sha256(token.encode("utf-8")).hexdigest()
    try:
        api_key = os.environ["RESEND_API_KEY"]
        sender = os.environ["RESEND_FROM_EMAIL"]
        frontend = os.environ.get("FRONTEND_BASE_URL", "http://localhost:3001").rstrip("/")
        reset_url = f"{frontend}/reset-password?{urlencode({'token': token})}"
        response = httpx.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "from": sender,
                "to": [email],
                "subject": "Reset your Brasaland password",
                "html": (
                    '<div style="font-family:Arial,sans-serif;line-height:1.6;max-width:560px;margin:auto;padding:24px;color:#182c24">'
                    '<h1 style="font-size:22px">Reset your password</h1>'
                    '<p>We received a request to reset the password for your account.</p>'
                    f'<p><a href="{html.escape(reset_url, quote=True)}" style="display:inline-block;padding:12px 18px;background:#176047;color:#fff;text-decoration:none">Choose a new password</a></p>'
                    f'<p style="overflow-wrap:anywhere">Or open this link: {html.escape(reset_url)}</p>'
                    f'<p>This link expires in {int(os.environ.get("PASSWORD_RESET_EXPIRE_MINUTES", "30"))} minutes and can only be used once.</p>'
                    '<p>If you did not request a password reset, you can ignore this email.</p></div>'
                ),
                "text": (
                    "We received a request to reset your Brasaland password. "
                    f"Open this link to choose a new password: {reset_url}\n\n"
                    f"This link expires in {int(os.environ.get('PASSWORD_RESET_EXPIRE_MINUTES', '30'))} minutes and can only be used once. "
                    "If you did not request this, you can ignore this email."
                ),
            },
            timeout=10.0,
        )
        response.raise_for_status()
    except Exception:
        database.table("password_reset_tokens").remove(Query().id == token_id)
        logger.exception("Could not send a password reset email for user %s.", user_id)


@auth_router.post("/forgot-password", response_model=MessageRead, status_code=200)
def forgot_password(
    payload: ForgotPasswordRequest,
    background_tasks: BackgroundTasks,
    request: Request,
    database: Database,
):
    email = str(payload.email).lower()
    record = database.table("users").get(Query().email == email)
    if record is not None:
        token = secrets.token_urlsafe(32)
        token_id = hashlib.sha256(token.encode("utf-8")).hexdigest()
        tokens = database.table("password_reset_tokens")
        tokens.remove(Query().user_id == record["id"])
        tokens.insert({
            "id": token_id,
            "user_id": record["id"],
            "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=request.app.state.password_reset_expiry)).isoformat(),
        })
        background_tasks.add_task(deliver_password_reset_email, database, record["id"], email, token)
    return {"message": "If that address is registered, you'll receive a reset link shortly."}


@auth_router.post("/reset-password", response_model=MessageRead, status_code=200)
def reset_password(payload: ResetPasswordRequest, database: Database):
    token_id = hashlib.sha256(payload.token.encode("utf-8")).hexdigest()
    tokens = database.table("password_reset_tokens")
    record = tokens.get(Query().id == token_id)
    if record is None:
        raise HTTPException(400, "Invalid or expired reset token.")
    try:
        expires_at = datetime.fromisoformat(record["expires_at"])
    except (KeyError, TypeError, ValueError):
        expires_at = datetime.min.replace(tzinfo=timezone.utc)
    if expires_at <= datetime.now(timezone.utc):
        tokens.remove(Query().user_id == record.get("user_id"))
        raise HTTPException(400, "Invalid or expired reset token.")
    user_id = record.get("user_id")
    user = database.table("users").get(Query().id == user_id)
    if user is None:
        tokens.remove(Query().user_id == user_id)
        raise HTTPException(400, "Invalid or expired reset token.")
    database.table("users").update(
        {"hashed_password": bcrypt.hash(payload.new_password)}, Query().id == user_id,
    )
    tokens.remove(Query().user_id == user_id)
    return {"message": "Password has been reset."}


@auth_router.post("/change-password", response_model=MessageRead, status_code=200)
def change_password(payload: ChangePasswordRequest, current: CurrentUser, database: Database):
    if not bcrypt.verify(payload.current_password, current.hashed_password):
        raise HTTPException(400, "Current password is incorrect.")
    database.table("users").update(
        {"hashed_password": bcrypt.hash(payload.new_password)}, Query().id == current.id,
    )
    database.table("password_reset_tokens").remove(Query().user_id == current.id)
    return {"message": "Password has been changed."}


@users_router.get("", response_model=list[UserListItem])
def list_users(current: CurrentUser, database: Database):
    if current.role != Role.admin:
        raise HTTPException(403, "Only admins may list users.")
    return database.table("users").all()


@users_router.get("/{user_id}", response_model=UserRead)
def read_user(user_id: str, current: CurrentUser, database: Database):
    require_owner_or_admin(current, user_id)
    return find_user(database, user_id)


@users_router.put("/{user_id}", response_model=UserRead)
def edit_user(user_id: str, payload: UserUpdate, current: CurrentUser, database: Database):
    require_owner_or_admin(current, user_id)
    if {"role", "is_active"} & payload.model_fields_set and current.role != Role.admin:
        raise HTTPException(403, "Only admins may change roles or account activation.")
    return update_user(database, user_id, payload)


@users_router.delete("/{user_id}", status_code=204, response_model=None)
def remove_user(user_id: str, current: CurrentUser, database: Database):
    require_owner_or_admin(current, user_id)
    delete_user(database, user_id)


@profiles_router.get("/me", response_model=ProfileRead)
def read_profile(current: CurrentUser, database: Database):
    return find_profile(database, current.id)


@profiles_router.put("/me", response_model=ProfileRead)
def edit_profile(payload: ProfileUpdate, current: CurrentUser, database: Database):
    find_profile(database, current.id)
    database.table("profiles").update(payload.model_dump(exclude_unset=True), Query().user_id == current.id)
    return find_profile(database, current.id)


@auth_router.get("/me", response_model=CurrentUserRead)
def auth_me(current: CurrentUser, database: Database):
    return {**current.model_dump(), "profile": find_profile(database, current.id)}