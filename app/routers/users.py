from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import UserCreate, UserResponse
from app import crud

router = APIRouter(
    prefix="/users",
    tags=["users"]
)

@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(user: UserCreate, db: Session = Depends(get_db)):
    """
    Create a new user.
    """
    return crud.create_user(db=db, user=user)

@router.get("", response_model=List[UserResponse])
def list_users(db: Session = Depends(get_db)):
    """
    List all users in the system.
    """
    return crud.get_users(db=db)
