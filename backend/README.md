# AuraRupee Backend

Backend foundation for AuraRupee - a gamified financial management application for college students.

## Tech Stack

- Python 3.11+
- FastAPI
- Uvicorn
- SQLAlchemy 2.0 (async)
- SQLite
- Pydantic v2
- python-dotenv
- Pytest

## Structure

```
backend/
  app/
    main.py              # FastAPI app, CORS, logging, error handling, health endpoint
    core/
      config.py          # Environment-based configuration (pydantic-settings)
    database/
      connection.py      # SQLAlchemy async engine, session, dependency
      base.py            # Declarative Base
    models/              # ORM models (user, transaction, budget, spend_boss, quest, token_ledger)
    schemas/             # Pydantic schemas (transaction)
    routers/             # API routers (transactions)
    services/            # Business services (transaction_service)
    engines/             # Game/finance engines (to be added)
  tests/
    test_main.py         # App init + health endpoint tests
    test_database.py     # Database connectivity tests
    test_models.py       # ORM model tests
    test_transactions.py # Transaction API tests
  requirements.txt
  .env.example
  README.md
```

## Installation (PowerShell)

```powershell
# 1. Create and activate a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Copy environment example
Copy-Item .env.example .env
```

## Server startup

```powershell
# From the backend/ directory
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Swagger UI: http://localhost:8000/docs  
Health endpoint: GET http://localhost:8000/api/v1/health

## Tests

```powershell
pytest
```

## Transaction API

The Transaction Management API lives under `app/routers/transactions.py` and is registered in `app/main.py`.

All endpoints require the `X-User-Id` request header identifying the caller. Users can only access their own transactions.

### Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/transactions/` | Create a transaction |
| GET | `/api/v1/transactions/` | List transactions (filter + paginate) |
| GET | `/api/v1/transactions/{transaction_id}` | Get a transaction by id |
| PUT | `/api/v1/transactions/{transaction_id}` | Update a transaction |
| DELETE | `/api/v1/transactions/{transaction_id}` | Delete a transaction |
| GET | `/api/v1/transactions/summary/{user_id}` | Income/expense summary + category breakdown |

### Request examples

**Create a transaction**

```http
POST /api/v1/transactions/
X-User-Id: 1
Content-Type: application/json

{
  "user_id": 1,
  "amount": "49.99",
  "category": "Food",
  "merchant": "Cafe",
  "description": "Lunch",
  "transaction_type": "EXPENSE"
}
```

**List with filtering and pagination**

```http
GET /api/v1/transactions/?category=Food&transaction_type=EXPENSE&page=1&page_size=20
X-User-Id: 1
```

**Date filtering** (ISO 8601)

```http
GET /api/v1/transactions/?start_date=2026-01-01T00:00:00Z&end_date=2026-01-31T23:59:59Z
X-User-Id: 1
```

### Response examples

**Create / Get / Update** (TransactionResponse)

```json
{
  "id": 1,
  "user_id": 1,
  "amount": "49.99",
  "category": "Food",
  "merchant": "Cafe",
  "description": "Lunch",
  "transaction_type": "EXPENSE",
  "created_at": "2026-01-05T10:00:00",
  "updated_at": "2026-01-05T10:00:00"
}
```

**List** (TransactionListResponse)

```json
{
  "transactions": [...],
  "total": 5,
  "page": 1,
  "page_size": 20
}
```

**Summary** (TransactionSummaryResponse)

```json
{
  "user_id": 1,
  "total_income": "15000.00",
  "total_expenses": "8500.00",
  "net_balance": "6500.00",
  "transaction_count": 12,
  "category_breakdown": {
    "Food": "2500.00",
    "Transport": "1000.00",
    "Shopping": "5000.00"
  }
}
```

### Testing with Swagger

1. Start the server: `uvicorn app.main:app --reload`
2. Open http://localhost:8000/docs
3. Expand any `POST`/`PUT` endpoint and click **Try it out**
4. Add the header `X-User-Id: <your-user-id>` and a JSON body
5. Click **Execute**

### Validation rules

- `amount` must be a decimal greater than zero (never float).
- `category` must not be empty.
- `transaction_type` must be `INCOME` or `EXPENSE`.
- `merchant` and `description` are optional.
- Maximum page size is 100.
- `start_date` must be on or before `end_date`.

