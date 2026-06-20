import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AppUser, UserSession
from app.auth import (
    verify_password, 
    create_access_token, 
    get_current_user
)
from app.schemas import LoginRequest, TokenResponse, LogoutRequest

router = APIRouter(prefix="/auth", tags=["Authentication"])

# ==========================================================
# LOGIN: Creates JWT and persistent session
# ==========================================================
@router.post("/login", response_model=TokenResponse)
def login(request: LoginRequest, req: Request, db: Session = Depends(get_db)):
    # 1. Verify User exists
    user = db.query(AppUser).filter(AppUser.email == request.email).first()

    if not user or not verify_password(request.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is deactivated",
        )

    # 2. Create a unique Session ID
    session_id = str(uuid.uuid4())

    # 3. Create JWT (Including session_id in the payload)
    token_data = {
        "user_id": user.id,
        "email": user.email,
        "role": user.role,
        "session_id": session_id,
    }
    access_token = create_access_token(token_data)

    # 4. Record the session in the database
    new_session = UserSession(
        user_id=user.id,
        session_id=session_id,
        ip_address=req.client.host,
        user_agent=req.headers.get("user-agent"),
        login_at=datetime.now(timezone.utc)
    )

    db.add(new_session)
    db.commit()

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "session_id": session_id,
    }


# ==========================================================
# LOGOUT: Inactivates the session immediately
# ==========================================================
@router.post("/logout")
def logout(
    request: LogoutRequest,
    current_user: AppUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Find the specific session associated with this user
    session = (
        db.query(UserSession)
        .filter(
            UserSession.session_id == request.session_id,
            UserSession.user_id == current_user.id,
            UserSession.logout_at == None  # Only log out active sessions
        )
        .first()
    )

    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active session not found"
        )

    # Mark the session as ended
    session.logout_at = datetime.now(timezone.utc)
    db.commit()

    return {"message": "Logged out successfully"}


# ==========================================================
# ME: Get currently logged in user info
# ==========================================================
@router.get("/me")
def get_me(current_user: AppUser = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "email": current_user.email,
        "full_name": current_user.full_name,
        "role": current_user.role
    }