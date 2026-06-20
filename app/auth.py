import os
from datetime import datetime, timedelta, timezone
from typing import Optional

from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AppUser, UserSession

# ===============================
# ENV CONFIG
# ===============================
SECRET_KEY = os.getenv("SECRET_KEY", "your-super-secret-key") 
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 60))

# ===============================
# PASSWORD HASHING
# ===============================
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

# ===============================
# JWT TOKEN CREATION
# ===============================
def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

# ===============================
# JWT VERIFICATION & SESSION CHECK
# ===============================
security = HTTPBearer()

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
):
    token = credentials.credentials

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        
        user_id: Optional[int] = payload.get("user_id")
        session_id: Optional[str] = payload.get("session_id") # Critical for session tracking

        if user_id is None or session_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload",
            )

    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )

    # DATABASE VALIDATION:
    # 1. Fetch user
    # 2. Ensure they have a record in user_sessions matching this session_id
    # 3. Ensure they haven't logged out (logout_at is NULL)
    user = (
        db.query(AppUser)
        .join(UserSession, AppUser.id == UserSession.user_id)
        .filter(
            AppUser.id == user_id,
            UserSession.session_id == session_id,
            UserSession.logout_at == None 
        )
        .first()
    )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired, logged out, or user not found",
        )

    return user

# ===============================
# ROLE-BASED ACCESS
# ===============================
def require_admin(current_user: AppUser = Depends(get_current_user)):
    if current_user.role != "ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )
    return current_user