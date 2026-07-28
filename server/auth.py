import os
import bcrypt
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from server.database import get_db
from server import models

router = APIRouter()

SECRET_KEY           = os.getenv("SECRET_KEY", "change-this-in-production")
ALGORITHM            = "HS256"
TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


# ── Schemas ───────────────────────────────────────────────────────────────────
class UserCreate(BaseModel):
    email:     EmailStr
    full_name: str
    password:  str
    phone:     str = ""
    address:   str = ""


class UserOut(BaseModel):
    id:        int
    email:     str
    full_name: str
    phone:     str | None = None
    address:   str | None = None
    is_admin:  bool = False

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type:   str
    user:         UserOut


# ── Helpers ───────────────────────────────────────────────────────────────────
def hash_password(password: str) -> str:
    pw = password[:72].encode("utf-8")
    return bcrypt.hashpw(pw, bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    pw = plain[:72].encode("utf-8")
    return bcrypt.checkpw(pw, hashed.encode("utf-8"))


HARDCODED_ADMIN_EMAIL = "admin@ecomsols.com"
HARDCODED_ADMIN_PASSWORD = "admin@123456"


def create_access_token(user_id: int) -> str:
    payload = {
        "sub": str(user_id),
        "exp": datetime.utcnow() + timedelta(minutes=TOKEN_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db:    Session = Depends(get_db),
) -> models.User:
    exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        if not user_id:
            raise exc
    except JWTError:
        raise exc

    user = db.query(models.User).filter(models.User.id == int(user_id)).first()
    if not user or not user.is_active:
        raise exc
    return user


def require_admin(current_user: models.User = Depends(get_current_user)) -> models.User:
    if not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user


# ── Routes ────────────────────────────────────────────────────────────────────
@router.post("/register", response_model=Token, status_code=201)
def register(payload: UserCreate, db: Session = Depends(get_db)):
    try:
        if db.query(models.User).filter(models.User.email == payload.email).first():
            raise HTTPException(status_code=400, detail="Email already registered")

        user = models.User(
            email=payload.email,
            full_name=payload.full_name,
            hashed_password=hash_password(payload.password),
            phone=payload.phone or None,
            address=payload.address or None,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return {
            "access_token": create_access_token(user.id),
            "token_type":   "bearer",
            "user":         user,
        }
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Registration error: {str(e)}")


@router.post("/login", response_model=Token)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db:        Session = Depends(get_db),
):
    try:
        user = db.query(models.User).filter(
            models.User.email == form_data.username
        ).first()

        # Dev shortcut: allow a single hardcoded admin login credentials.
        # Still requires the user row to exist so DB `is_admin` controls UI access.
        is_hardcoded_admin_login = (
            (form_data.username or "").strip().lower() == HARDCODED_ADMIN_EMAIL.lower()
            and form_data.password == HARDCODED_ADMIN_PASSWORD
        )

        if not user or (
            not is_hardcoded_admin_login
            and not verify_password(form_data.password, user.hashed_password)
        ):
            raise HTTPException(status_code=401, detail="Invalid email or password")
        if not user.is_active:
            raise HTTPException(status_code=403, detail="Account is disabled")
        return {
            "access_token": create_access_token(user.id),
            "token_type":   "bearer",
            "user":         user,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Login error: {str(e)}")


@router.get("/me", response_model=UserOut)
def me(current_user: models.User = Depends(get_current_user)):
    return current_user