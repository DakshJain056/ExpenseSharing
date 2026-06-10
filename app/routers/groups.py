from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import GroupCreate, GroupResponse, UserResponse, GroupMemberAdd
from app import crud

router = APIRouter(
    prefix="/groups",
    tags=["groups"]
)

@router.post("", response_model=GroupResponse, status_code=status.HTTP_201_CREATED)
def create_group(group: GroupCreate, db: Session = Depends(get_db)):
    """
    Create a new group.
    """
    return crud.create_group(db=db, group=group)

@router.post("/{group_id}/members", status_code=status.HTTP_200_OK)
def add_user_to_group(group_id: int, member_data: GroupMemberAdd, db: Session = Depends(get_db)):
    """
    Add a user to a group.
    """
    crud.add_user_to_group(db=db, group_id=group_id, user_id=member_data.user_id)
    return {"message": f"Successfully added user with ID {member_data.user_id} to group {group_id}"}

@router.get("/{group_id}/members", response_model=List[UserResponse])
def list_group_members(group_id: int, db: Session = Depends(get_db)):
    """
    Return all members belonging to a group.
    """
    members = crud.get_group_members(db=db, group_id=group_id)
    return members
