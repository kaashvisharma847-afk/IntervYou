from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from app import schemas, models, utils
from app.dependencies import get_db, get_current_user

router = APIRouter()

oauth_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

@router.post("/auth/register", response_model=schemas.auth.Token)
def register(user_in: schemas.auth.UserRegister, db: Session = Depends(get_db)):
    # Check if email already exists
    existing_user = db.query(models.User).filter(models.User.email == user_in.email).first()
    if existing_user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")
    hashed_password = utils.security.get_password_hash(user_in.password)
    new_user = models.User(
        name=user_in.name,
        email=user_in.email,
        hashed_password=hashed_password,
        target_role=user_in.target_role,
        experience_level=user_in.experience_level,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    access_token = utils.security.create_access_token(data={"sub": str(new_user.id)})
    return schemas.auth.Token(access_token=access_token, user=new_user)

@router.post("/auth/login", response_model=schemas.auth.Token)
def login(credentials: schemas.auth.UserLogin, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == credentials.email).first()
    if not user or not utils.security.verify_password(credentials.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    access_token = utils.security.create_access_token(data={"sub": str(user.id)})
    return schemas.auth.Token(access_token=access_token, user=user)

@router.get("/auth/me", response_model=schemas.auth.UserResponse)
def read_current_user(current_user: models.User = Depends(get_current_user)):
    return current_user

@router.post("/auth/firebase-sync", response_model=schemas.auth.UserResponse)
def firebase_sync(
    payload: schemas.auth.FirebaseSyncRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    if payload.name and payload.name.strip():
        current_user.name = payload.name.strip()
    if payload.target_role:
        current_user.target_role = payload.target_role
    if payload.experience_level:
        current_user.experience_level = payload.experience_level
    db.commit()
    db.refresh(current_user)
    return current_user

@router.put("/auth/profile", response_model=schemas.auth.UserResponse)
def update_profile(
    profile_in: schemas.auth.UserUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    if profile_in.name is not None and profile_in.name.strip():
        current_user.name = profile_in.name.strip()
    if profile_in.target_role is not None:
        current_user.target_role = profile_in.target_role
    if profile_in.experience_level is not None:
        current_user.experience_level = profile_in.experience_level
    db.commit()
    db.refresh(current_user)
    return current_user

@router.post("/auth/change-password")
def change_password(
    payload: schemas.auth.PasswordChange,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    if not utils.security.verify_password(payload.current_password, current_user.hashed_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
    if len(payload.new_password) < 6:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="New password must be at least 6 characters")
    current_user.hashed_password = utils.security.get_password_hash(payload.new_password)
    db.commit()
    return {"message": "Password updated successfully"}
