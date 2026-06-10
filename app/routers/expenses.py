from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import ExpenseCreate, ExpenseResponse, SettlementCreate
from app import crud

router = APIRouter(
    tags=["expenses"]
)

@router.post("/expenses", response_model=ExpenseResponse, status_code=status.HTTP_201_CREATED)
def create_expense(expense: ExpenseCreate, db: Session = Depends(get_db)):
    """
    Record a shared expense.
    Supports EQUALLY, EXACT, PERCENTAGE, and SHARES split types.
    """
    db_expense = crud.create_expense(db=db, expense=expense)
    
    # Construct response manually to populate the paid_by user name and splits response details
    splits_response = [
        {
            "user_id": split.user_id,
            "user_name": split.user.name,
            "amount": split.amount
        }
        for split in db_expense.splits
    ]
    
    return {
        "id": db_expense.id,
        "group_id": db_expense.group_id,
        "paid_by": db_expense.payer.name,
        "paid_by_user_id": db_expense.paid_by,
        "amount": db_expense.amount,
        "description": db_expense.description,
        "split_type": db_expense.split_type,
        "is_settlement": db_expense.is_settlement,
        "created_at": db_expense.created_at,
        "splits": splits_response
    }

@router.post("/expenses/settle", response_model=ExpenseResponse, status_code=status.HTTP_201_CREATED)
@router.post("/settle", response_model=ExpenseResponse, status_code=status.HTTP_201_CREATED)
def settle_balance(settlement: SettlementCreate, db: Session = Depends(get_db)):
    """
    Record a settlement payment between two group members.
    This resolves balances by paying a debtor to a creditor.
    """
    db_expense = crud.create_settlement(db=db, settlement=settlement)
    
    splits_response = [
        {
            "user_id": split.user_id,
            "user_name": split.user.name,
            "amount": split.amount
        }
        for split in db_expense.splits
    ]
    
    return {
        "id": db_expense.id,
        "group_id": db_expense.group_id,
        "paid_by": db_expense.payer.name,
        "paid_by_user_id": db_expense.paid_by,
        "amount": db_expense.amount,
        "description": db_expense.description,
        "split_type": db_expense.split_type,
        "is_settlement": db_expense.is_settlement,
        "created_at": db_expense.created_at,
        "splits": splits_response
    }

@router.get("/groups/{group_id}/expenses", response_model=List[ExpenseResponse])
def list_group_expenses(group_id: int, db: Session = Depends(get_db)):
    """
    Return all expenses for a particular group.
    """
    expenses = crud.get_group_expenses(db=db, group_id=group_id)
    
    response = []
    for exp in expenses:
        splits_response = [
            {
                "user_id": split.user_id,
                "user_name": split.user.name,
                "amount": split.amount
            }
            for split in exp.splits
        ]
        
        response.append({
            "id": exp.id,
            "group_id": exp.group_id,
            "paid_by": exp.payer.name,
            "paid_by_user_id": exp.paid_by,
            "amount": exp.amount,
            "description": exp.description,
            "split_type": exp.split_type,
            "is_settlement": exp.is_settlement,
            "created_at": exp.created_at,
            "splits": splits_response
        })
        
    return response
