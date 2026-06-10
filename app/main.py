from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from app.config import PROJECT_NAME, VERSION
from app.database import Base, engine
from app.routers import users, groups, expenses, balances

# Initialize Database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=PROJECT_NAME,
    version=VERSION,
    description="A robust backend service for tracking shared expenses, calculating group balances, and offering smart debt settlements."
)

# Register Routers
app.include_router(users.router)
app.include_router(groups.router)
app.include_router(expenses.router)
app.include_router(balances.router)

@app.get("/", include_in_schema=False)
def root_redirect():
    """Redirect root path to interactive Swagger documentation."""
    return RedirectResponse(url="/docs")
