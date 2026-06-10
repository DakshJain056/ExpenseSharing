from typing import Optional, Dict, List
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app import crud
from app.services.settlement import simplify_debts

router = APIRouter(
    tags=["balances"]
)

@router.get("/balances")
def get_balances(group_id: Optional[int] = Query(None, description="Filter balances by a specific group ID"), db: Session = Depends(get_db)):
    """
    Get the net balances between all users in a structured format.
    If group_id is provided, only calculates balances based on expenses in that group.
    """
    return crud.get_pairwise_balances(db=db, group_id=group_id)

@router.get("/groups/{group_id}/balances")
def get_group_balances(group_id: int, db: Session = Depends(get_db)):
    """
    Get the net balances between users for a specific group.
    """
    return crud.get_pairwise_balances(db=db, group_id=group_id)

@router.get("/balances/settlements")
def get_simplified_settlements(group_id: Optional[int] = Query(None, description="Filter settlements by a specific group ID"), db: Session = Depends(get_db)):
    """
    Get the smart simplified debt settlement suggestions (Product Enhancement).
    This minimizes the number of transactions and amount transferred between group members.
    """
    # 1. Fetch net balances (paid - split) for each user
    net_balances = crud.get_net_balances(db=db, group_id=group_id)
    
    # 2. Run the simplification algorithm
    simplified = simplify_debts(net_balances)
    
    # Convert Decimals to float for JSON serialization
    for s in simplified:
        s["amount"] = float(s["amount"])
        
    return simplified

@router.get("/groups/{group_id}/settlements")
def get_group_simplified_settlements(group_id: int, db: Session = Depends(get_db)):
    """
    Get the smart simplified debt settlement suggestions for a specific group (Product Enhancement).
    """
    return get_simplified_settlements(group_id=group_id, db=db)
