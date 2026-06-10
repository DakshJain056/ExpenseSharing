import os
from dotenv import load_dotenv

# Load environmental variables from .env file
load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./expense_sharing.db")
PROJECT_NAME = "Expense Sharing API"
VERSION = "1.0.0"
