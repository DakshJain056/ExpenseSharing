from decimal import Decimal
from typing import Dict, List

def simplify_debts(balances: Dict[str, Decimal]) -> List[Dict]:
    """
    Greedy algorithm to simplify debts among users.
    
    balances: A dictionary mapping user names to their net balance (amount paid - amount owed).
              Positive values indicate they are owed money (creditors).
              Negative values indicate they owe money (debtors).
              
    Returns a list of simplified transactions, each represented as a dictionary:
    {
        "from_user": "DebtorName",
        "to_user": "CreditorName",
        "amount": Decimal
    }
    """
    debtors = []
    creditors = []
    
    EPSILON = Decimal("0.01")
    
    for user, balance in balances.items():
        rounded_balance = round(balance, 2)
        if rounded_balance < -EPSILON:
            debtors.append((user, rounded_balance))
        elif rounded_balance > EPSILON:
            creditors.append((user, rounded_balance))
            
    # Sort debtors ascending (most negative first, i.e., owes the most)
    # Sort creditors descending (most positive first, i.e., is owed the most)
    debtors.sort(key=lambda x: x[1])
    creditors.sort(key=lambda x: x[1], reverse=True)
    
    settlements = []
    
    i, j = 0, 0
    while i < len(debtors) and j < len(creditors):
        debtor_name, debtor_bal = debtors[i]
        creditor_name, creditor_bal = creditors[j]
        
        # Amount to settle is the minimum of debtor's debt and creditor's credit
        amount_to_pay = min(abs(debtor_bal), creditor_bal)
        amount_to_pay = round(amount_to_pay, 2)
        
        if amount_to_pay > 0:
            settlements.append({
                "from_user": debtor_name,
                "to_user": creditor_name,
                "amount": amount_to_pay
            })
            
        # Update balances
        debtors[i] = (debtor_name, debtor_bal + amount_to_pay)
        creditors[j] = (creditor_name, creditor_bal - amount_to_pay)
        
        # Advance pointers if fully settled
        if abs(debtors[i][1]) < EPSILON:
            i += 1
        if creditors[j][1] < EPSILON:
            j += 1
            
    return settlements
