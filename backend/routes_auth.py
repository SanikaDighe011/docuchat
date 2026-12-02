from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

import models
from auth import create_token, get_current_user, hash_password, verify_password
from database import get_db
from rate_limit import AttemptLimiter
from schemas import LoginRequest, SignupRequest, TokenResponse, UserOut

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

login_by_pair = AttemptLimiter(5, 15 * 60, "Too many failed sign-in attempts.")
login_by_ip = AttemptLimiter(20, 15 * 60, "Too many failed sign-in attempts from this network.")
signup_by_ip = AttemptLimiter(10, 60 * 60, "Too many sign-ups from this network.")

# A real hash of a throwaway password. When the email does not exist we still check
# against it, so a missing email and a wrong password take the same time to answer.
DUMMY_HASH = hash_password("not-a-real-password-1")


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.post("/signup", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def signup(data: SignupRequest, request: Request, db: Session = Depends(get_db)):
    ip = client_ip(request)
    signup_by_ip.check(ip)
    signup_by_ip.record(ip)

    email = data.email.lower().strip()

    if db.query(models.User).filter(models.User.email == email).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = models.User(
        full_name=data.full_name,
        email=email,
        password_hash=hash_password(data.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_token(user.id, token_version=user.token_version or 0)
    return {"access_token": token, "token_type": "bearer", "user": user}


@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, request: Request, db: Session = Depends(get_db)):
    email = data.email.lower().strip()
    ip = client_ip(request)
    pair = f"{ip}|{email}"

    login_by_ip.check(ip)
    login_by_pair.check(pair)

    user = db.query(models.User).filter(models.User.email == email).first()
    ok = verify_password(data.password, user.password_hash if user else DUMMY_HASH)

    # Same message for "no such email" and "wrong password", so attackers
    # can't discover which emails are registered.
    if user is None or not ok:
        login_by_ip.record(ip)
        login_by_pair.record(pair)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
        )

    login_by_pair.reset(pair)
    token = create_token(
        user.id, remember_me=data.remember_me, token_version=user.token_version or 0
    )
    return {"access_token": token, "token_type": "bearer", "user": user}


@router.get("/me", response_model=UserOut)
def me(current_user: models.User = Depends(get_current_user)):
    return current_user