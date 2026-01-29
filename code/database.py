import os
from sqlmodel import SQLModel, create_engine, Session

"""
Database configuration and setup.
"""

# SQLite database file
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sqlite_file_name = os.path.join(BASE_DIR, "data", "evaluation.db")
sqlite_url = f"sqlite:///{sqlite_file_name}"

engine = create_engine(sqlite_url)

def create_db_and_tables():
    """
    Creates tables if they do not exist.
    """
    SQLModel.metadata.create_all(engine)

def get_session():
    """
    Returns a new database session.
    """
    return Session(engine)
