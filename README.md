# Expense Sharing Backend Service

A robust backend service built with **FastAPI**, **SQLAlchemy**, and **PostgreSQL** (with SQLite fallback) designed to help groups of friends track shared expenses, calculate balances, and optimize debt settlements.

---

## Features

### Core Features
- **User Management**: Create and list users.
- **Group Management**: Create groups, add users to groups, and list group members.
- **Expense Tracking**: Add expenses with default equal splits.
- **Pairwise Balances**: Calculate who owes whom how much within a group or globally.

### Bonus Features (Implemented)
- **Unequal Expense Splits**: Support splitting by `EXACT` amounts, `PERCENTAGE`, or weighted `SHARES`.
- **Balance Settlement**: Record 1-to-1 payments to settle/reduce debts.

### Product Enhancement (Implemented)
- **Smart Settlement Suggestions (Debt Simplification)**: Uses a greedy matching algorithm (similar to Splitwise's "Simplify Debts") to minimize the total number of transactions and cash moved between members of a group.

---

## Technical Stack
- **Framework**: FastAPI (Python)
- **Database**: PostgreSQL (Docker environment) / SQLite (Local fallback environment)
- **ORM**: SQLAlchemy
- **Data Validation**: Pydantic
- **Containerization**: Docker & Docker Compose

---

## Database Schema Explanation

Below is the entity-relationship model and database design choices:

```mermaid
erDiagram
    users {
        int id PK
        string name UK
    }
    groups {
        int id PK
        string name
    }
    group_members {
        int group_id PK, FK
        int user_id PK, FK
    }
    expenses {
        int id PK
        int group_id FK
        int paid_by FK
        numeric amount
        string description
        string split_type
        boolean is_settlement
        datetime created_at
    }
    expense_splits {
        int id PK
        int expense_id FK
        int user_id FK
        numeric amount
    }

    users ||--o{ group_members : "is member of"
    groups ||--o{ group_members : "contains"
    groups ||--o{ expenses : "has"
    users ||--o{ expenses : "pays"
    expenses ||--o{ expense_splits : "is split into"
    users ||--o{ expense_splits : "owes share in"
```

### Critical Design Rationale:
1. **Splits Materialization**: Splitting details are computed and saved to the `expense_splits` table *at the time of creation*. Historical splits are preserved as they occurred; adding or removing group members in the future will not retroactively alter past balances.
2. **Precision Handling**: Expense and split amounts are stored using the `Numeric(10, 2)` (Decimal) type instead of standard floating-point numbers. This avoids floating-point rounding errors common in monetary calculations.
3. **Remainder Distribution**: If dividing an amount results in fractional cents (e.g. splitting ₹10.00 among 3 people = ₹3.3333...), the service automatically calculates the remainder (₹0.01) and distributes it deterministically to group members. Thus, `sum(splits) == expense.amount` always holds true.
4. **Cascading Deletes**: If a group or user is deleted, all related memberships, expenses, and splits are cleaned up automatically via foreign key constraints (`ondelete="CASCADE"`).

---

## Product Enhancement: Debt Simplification

### Why this feature?
In trips with multiple people, pairwise balances can become highly convoluted. For example:
- *Rahul* owes *Mohit* ₹100
- *Mohit* owes *Ankit* ₹100

Without simplification, this requires two separate money transfers. Debt simplification bypasses the middleman:
- *Rahul* pays *Ankit* ₹100 directly.

This reduces the cognitive load, transaction fees, and the overall number of operations.

### How it works
The backend fetches the absolute net balance (`total paid - total split share`) of all users.
1. Users are grouped into **Debtors** (net balance < 0) and **Creditors** (net balance > 0).
2. The algorithm sorts both lists and greedily matches the largest debtor with the largest creditor.
3. A transaction is suggested for the smaller of the two absolute amounts.
4. Balances are updated, and the process repeats until all debts are resolved.

*Complexity*: $O(N \log N)$ (due to sorting). It is fast, efficient, and fits perfectly in a real-time endpoint.

---

## Setup Instructions

### Option 1: Quick Local Setup (SQLite)

No external database installation is required; the server will automatically create a local SQLite database file `expense_sharing.db`.

1. **Clone and navigate to the project directory**:
   ```bash
   cd ExpenseSharing
   ```

2. **Create and activate virtual environment**:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Start the FastAPI server**:
   ```bash
   uvicorn app.main:app --reload
   ```

5. **Access the API Documentation**:
   Open [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) in your browser to interact with the endpoints.

---

### Option 2: Docker Compose Setup (PostgreSQL)

This launches the FastAPI application along with an isolated PostgreSQL database container.

1. **Clone and navigate to the project directory**:
   ```bash
   cd ExpenseSharing
   ```

2. **Start the services**:
   ```bash
   docker-compose up --build -d
   ```

3. **Access the API Documentation**:
   Open [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) in your browser.

4. **Stop the services**:
   ```bash
   docker-compose down -v
   ```

---

## API Documentation Reference

Below is a summary of the core endpoints.

### Users
- **`POST /users`**: Create a new user.
  - *Request Body*: `{"name": "Mohit"}`
  - *Response*: `{"id": 1, "name": "Mohit"}`
- **`GET /users`**: List all users.

### Groups
- **`POST /groups`**: Create a new group.
  - *Request Body*: `{"name": "Goa Trip"}`
  - *Response*: `{"id": 1, "name": "Goa Trip"}`
- **`POST /groups/{group_id}/members`**: Add a user to a group.
  - *Request Body*: `{"user_id": 2}`
- **`GET /groups/{group_id}/members`**: List all members of a group.

### Expenses & Settlements
- **`POST /expenses`**: Add a shared expense (default split: equally).
  - *Request Body (Equal Split)*:
    ```json
    {
      "group_id": 1,
      "paid_by": 1,
      "amount": 1200,
      "description": "Dinner"
    }
    ```
  - *Request Body (Custom splits - EXACT)*:
    ```json
    {
      "group_id": 1,
      "paid_by": 1,
      "amount": 1000,
      "description": "Cab Ride",
      "split_type": "EXACT",
      "splits": [
        {"user_id": 1, "amount": 500},
        {"user_id": 2, "amount": 300},
        {"user_id": 3, "amount": 200}
      ]
    }
    ```
- **`POST /settle`** (alias: `/expenses/settle`): Settle a balance between two users.
  - *Request Body*:
    ```json
    {
      "group_id": 1,
      "payer_id": 2,
      "receiver_id": 1,
      "amount": 400
    }
    ```
- **`GET /groups/{group_id}/expenses`**: List all expenses for a group.

### Balances & Settlements
- **`GET /balances`**: Get net pairwise balances between users.
  - *Optional Query Filter*: `group_id` (e.g. `/balances?group_id=1`)
  - *Response*:
    ```json
    {
      "Rahul": {
        "owes": {
          "Mohit": 400.0
        }
      }
    }
    ```
- **`GET /balances/settlements`**: Suggest simplified settlement transactions (Smart Debt Simplification).
  - *Optional Query Filter*: `group_id` (e.g. `/balances/settlements?group_id=1`)
  - *Response*:
    ```json
    [
      {
        "from_user": "Rahul",
        "to_user": "Ankit",
        "amount": 100.0
      }
    ]
    ```

---

## Assumptions Made
1. **Group Membership**: Users must be members of a group before they can pay for or be included in any expense inside that group.
2. **Payer and splitting members**: The payer can be part of the split (they owe their portion to themselves, which is netted out in balance calculations), but they are not listed as "owing themselves" in the final pairwise output.
3. **Currency consistency**: All transactions inside a single group are assumed to be in the same currency.

---

## Future Improvements
If given more time, the following enhancements would be added:
1. **Pagination**: Add cursor-based pagination for the `GET /groups/{group_id}/expenses` endpoint to handle large volumes of expenses.
2. **Authentication/Authorization**: Add user registration/login (JWT) to secure endpoints and ensure members can only view or edit groups they belong to.
3. **Multi-currency Support**: Support multiple currencies within groups, retrieving real-time exchange rates to calculate balances in a single base currency.
4. **Expense Categories and Analytics**: Group expenses by category (e.g., Food, Transport, Accommodation) and show visualizations or summaries of spending trends.
