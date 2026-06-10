from decimal import Decimal
from typing import List, Dict, Tuple, Optional
from sqlalchemy.orm import Session
from sqlalchemy import func
from fastapi import HTTPException, status

from app.models import User, Group, Expense, ExpenseSplit, group_members
from app.schemas import UserCreate, GroupCreate, ExpenseCreate, SettlementCreate, SplitItem

# --- User CRUD ---
def create_user(db: Session, user: UserCreate) -> User:
    # Check if name is already taken
    existing_user = db.query(User).filter(User.name == user.name).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"User with name '{user.name}' already exists."
        )
    db_user = User(name=user.name)
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

def get_user(db: Session, user_id: int) -> Optional[User]:
    return db.query(User).filter(User.id == user_id).first()

def get_user_by_name(db: Session, name: str) -> Optional[User]:
    return db.query(User).filter(User.name == name).first()

def get_users(db: Session) -> List[User]:
    return db.query(User).order_by(User.id).all()

# --- Group CRUD ---
def create_group(db: Session, group: GroupCreate) -> Group:
    db_group = Group(name=group.name)
    db.add(db_group)
    db.commit()
    db.refresh(db_group)
    return db_group

def get_group(db: Session, group_id: int) -> Optional[Group]:
    return db.query(Group).filter(Group.id == group_id).first()

def get_groups(db: Session) -> List[Group]:
    return db.query(Group).order_by(Group.id).all()

def add_user_to_group(db: Session, group_id: int, user_id: int) -> Group:
    group = get_group(db, group_id)
    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Group with ID {group_id} not found."
        )
    user = get_user(db, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with ID {user_id} not found."
        )
    if user in group.members:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"User {user.name} is already a member of group {group.name}."
        )
    
    # Add association
    group.members.append(user)
    db.commit()
    db.refresh(group)
    return group

def get_group_members(db: Session, group_id: int) -> List[User]:
    group = get_group(db, group_id)
    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Group with ID {group_id} not found."
        )
    return group.members

# --- Remainder Distribution Utilities ---
def calculate_equal_splits(amount: Decimal, user_ids: List[int]) -> Dict[int, Decimal]:
    n = len(user_ids)
    if n == 0:
        return {}
    base = (amount / n).quantize(Decimal("0.01"), rounding="ROUND_DOWN")
    remainder = amount - (base * n)
    
    splits = {uid: base for uid in user_ids}
    cents = int(remainder / Decimal("0.01"))
    # Distribute the remainder cents one-by-one to users (using sorted IDs to be deterministic)
    sorted_uids = sorted(user_ids)
    for i in range(cents):
        splits[sorted_uids[i % n]] += Decimal("0.01")
    return splits

def calculate_weighted_splits(amount: Decimal, user_weights: Dict[int, Decimal]) -> Dict[int, Decimal]:
    total_weight = sum(user_weights.values())
    if total_weight <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Sum of weights must be greater than 0."
        )
    
    splits = {}
    for uid, weight in user_weights.items():
        splits[uid] = (amount * weight / total_weight).quantize(Decimal("0.01"), rounding="ROUND_DOWN")
        
    total_distributed = sum(splits.values())
    remainder = amount - total_distributed
    cents = int(remainder / Decimal("0.01"))
    
    sorted_uids = sorted(user_weights.keys())
    for i in range(cents):
        splits[sorted_uids[i % len(sorted_uids)]] += Decimal("0.01")
    return splits

# --- Expense CRUD ---
def create_expense(db: Session, expense: ExpenseCreate) -> Expense:
    # 1. Validate Group
    group = get_group(db, expense.group_id)
    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Group with ID {expense.group_id} not found."
        )
        
    # 2. Validate Payer
    payer = get_user(db, expense.paid_by)
    if not payer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Payer with ID {expense.paid_by} not found."
        )
        
    # 3. Ensure payer is a member of the group
    group_member_ids = {u.id for u in group.members}
    if expense.paid_by not in group_member_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payer must be a member of the group."
        )
        
    if len(group_member_ids) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot add an expense to a group with no members."
        )

    # 4. Determine splits dictionary {user_id: amount}
    calculated_splits: Dict[int, Decimal] = {}
    
    if expense.split_type == "EQUALLY":
        # Default splits equally to all group members
        calculated_splits = calculate_equal_splits(expense.amount, list(group_member_ids))
        
    else:
        # Custom splits validation
        if not expense.splits or len(expense.splits) == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Split details must be provided for split type '{expense.split_type}'."
            )
            
        # Verify all split user_ids are members of the group
        split_uids = {item.user_id for item in expense.splits}
        invalid_uids = split_uids - group_member_ids
        if invalid_uids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Users {list(invalid_uids)} are not members of the group."
            )
            
        if expense.split_type == "EXACT":
            # Verify all splits have amount
            for item in expense.splits:
                if item.amount is None:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Amount must be specified for each user in EXACT split."
                    )
            # Verify sum of exact amounts equals total expense amount
            total_split_amount = sum(item.amount for item in expense.splits)
            if total_split_amount != expense.amount:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Sum of split amounts ({total_split_amount}) must equal expense amount ({expense.amount})."
                )
            calculated_splits = {item.user_id: item.amount for item in expense.splits}
            
        elif expense.split_type == "PERCENTAGE":
            # Verify all splits have percentage
            for item in expense.splits:
                if item.percentage is None:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Percentage must be specified for each user in PERCENTAGE split."
                    )
            # Verify sum of percentages is 100%
            total_percentage = sum(item.percentage for item in expense.splits)
            if total_percentage != Decimal("100.00"):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Sum of percentages ({total_percentage}) must be exactly 100%."
                )
            weights = {item.user_id: item.percentage for item in expense.splits}
            calculated_splits = calculate_weighted_splits(expense.amount, weights)
            
        elif expense.split_type == "SHARES":
            # Verify all splits have shares
            for item in expense.splits:
                if item.shares is None or item.shares <= 0:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Shares must be specified and greater than 0 for each user in SHARES split."
                    )
            weights = {item.user_id: item.shares for item in expense.splits}
            calculated_splits = calculate_weighted_splits(expense.amount, weights)

    # 5. Create Expense
    db_expense = Expense(
        group_id=expense.group_id,
        paid_by=expense.paid_by,
        amount=expense.amount,
        description=expense.description,
        split_type=expense.split_type,
        is_settlement=False
    )
    db.add(db_expense)
    db.flush()  # Generate expense ID
    
    # 6. Create Expense Splits
    for uid, amt in calculated_splits.items():
        split_entry = ExpenseSplit(
            expense_id=db_expense.id,
            user_id=uid,
            amount=amt
        )
        db.add(split_entry)
        
    db.commit()
    db.refresh(db_expense)
    return db_expense

def get_group_expenses(db: Session, group_id: int) -> List[Expense]:
    # Check if group exists
    group = get_group(db, group_id)
    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Group with ID {group_id} not found."
        )
    return db.query(Expense).filter(Expense.group_id == group_id).order_by(Expense.created_at).all()

# --- Settle Balance CRUD ---
def create_settlement(db: Session, settlement: SettlementCreate) -> Expense:
    # 1. Validate Group
    group = get_group(db, settlement.group_id)
    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Group with ID {settlement.group_id} not found."
        )
        
    # 2. Validate Payer & Receiver
    payer = get_user(db, settlement.payer_id)
    if not payer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Payer with ID {settlement.payer_id} not found."
        )
    receiver = get_user(db, settlement.receiver_id)
    if not receiver:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Receiver with ID {settlement.receiver_id} not found."
        )
        
    # 3. Ensure both are in the group
    group_member_ids = {u.id for u in group.members}
    if settlement.payer_id not in group_member_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Payer {payer.name} is not a member of the group."
        )
    if settlement.receiver_id not in group_member_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Receiver {receiver.name} is not a member of the group."
        )
    if settlement.payer_id == settlement.receiver_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A user cannot settle balances with themselves."
        )

    # 4. Create Settlement as a special Expense
    # Payer pays settlement.amount. The beneficiary is Receiver (split 100% of amount).
    db_expense = Expense(
        group_id=settlement.group_id,
        paid_by=settlement.payer_id,
        amount=settlement.amount,
        description=f"Settlement: {payer.name} paid {receiver.name}",
        split_type="EXACT",
        is_settlement=True
    )
    db.add(db_expense)
    db.flush()
    
    # Split entry: receiver owes payer settlement.amount for this transaction
    split_entry = ExpenseSplit(
        expense_id=db_expense.id,
        user_id=settlement.receiver_id,
        amount=settlement.amount
    )
    db.add(split_entry)
    
    db.commit()
    db.refresh(db_expense)
    return db_expense

# --- Balance Calculation Engine ---
def get_pairwise_balances(db: Session, group_id: Optional[int] = None) -> Dict[str, Dict[str, Decimal]]:
    """
    Computes net pairwise balances.
    Returns:
    {
       "DebtorName": {
           "owes": {
               "CreditorName": Amount
           }
       }
    }
    """
    # 1. Fetch all expenses and their splits
    query = db.query(Expense)
    if group_id is not None:
        group = get_group(db, group_id)
        if not group:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Group with ID {group_id} not found."
            )
        query = query.filter(Expense.group_id == group_id)
        
    expenses = query.all()
    
    # 2. Accumulate who owes whom directly per expense
    # debts[U][P] = User U owes Payer P how much
    debts: Dict[str, Dict[str, Decimal]] = {}
    
    # Fetch all user names to keep it structured by names
    all_users = {u.id: u.name for u in db.query(User).all()}
    
    for expense in expenses:
        payer_name = all_users.get(expense.paid_by)
        if not payer_name:
            continue
            
        for split in expense.splits:
            debtor_name = all_users.get(split.user_id)
            if not debtor_name or debtor_name == payer_name:
                continue
                
            amount = split.amount
            if debtor_name not in debts:
                debts[debtor_name] = {}
            debts[debtor_name][payer_name] = debts[debtor_name].get(payer_name, Decimal("0.00")) + amount

    # 3. Net out pairwise debts
    # E.g., if A owes B 100 and B owes A 40, net is A owes B 60.
    all_names = sorted(list(all_users.values()))
    net_debts: Dict[str, Dict[str, Decimal]] = {}
    
    for i in range(len(all_names)):
        u1 = all_names[i]
        for j in range(i + 1, len(all_names)):
            u2 = all_names[j]
            
            u1_to_u2 = debts.get(u1, {}).get(u2, Decimal("0.00"))
            u2_to_u1 = debts.get(u2, {}).get(u1, Decimal("0.00"))
            
            if u1_to_u2 > u2_to_u1:
                diff = u1_to_u2 - u2_to_u1
                if diff > Decimal("0.01"):
                    if u1 not in net_debts:
                        net_debts[u1] = {}
                    net_debts[u1][u2] = diff
            elif u2_to_u1 > u1_to_u2:
                diff = u2_to_u1 - u1_to_u2
                if diff > Decimal("0.01"):
                    if u2 not in net_debts:
                        net_debts[u2] = {}
                    net_debts[u2][u1] = diff

    # Format output to match exact structure:
    # { "Rahul": { "owes": { "Mohit": 400 } } }
    formatted_balances = {}
    for debtor, creditors in net_debts.items():
        if creditors:
            formatted_balances[debtor] = {
                "owes": {creditor: float(amount) for creditor, amount in creditors.items()}
            }
            
    return formatted_balances

def get_net_balances(db: Session, group_id: Optional[int] = None) -> Dict[str, Decimal]:
    """
    Computes the net balance of each user (amount paid - amount split).
    """
    # Get all users
    users = db.query(User).all()
    net_balances = {u.name: Decimal("0.00") for u in users}
    
    # Query total paid per user name
    paid_query = db.query(User.name, func.sum(Expense.amount)).join(Expense, User.id == Expense.paid_by)
    if group_id is not None:
        paid_query = paid_query.filter(Expense.group_id == group_id)
    paid_results = paid_query.group_by(User.name).all()
    
    for name, total_paid in paid_results:
        if total_paid:
            net_balances[name] += Decimal(str(total_paid))
            
    # Query total split share per user name
    split_query = db.query(User.name, func.sum(ExpenseSplit.amount)).join(ExpenseSplit, User.id == ExpenseSplit.user_id).join(Expense, Expense.id == ExpenseSplit.expense_id)
    if group_id is not None:
        split_query = split_query.filter(Expense.group_id == group_id)
    split_results = split_query.group_by(User.name).all()
    
    for name, total_split in split_results:
        if total_split:
            net_balances[name] -= Decimal(str(total_split))
            
    return net_balances
