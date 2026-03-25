"""Database configuration and setup for the evaluation framework.

This module handles the initialization of the SQLite database using SQLModel
and provides a session factory for database operations.
"""

import os
from sqlmodel import SQLModel, create_engine, Session

# SQLite database file
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sqlite_file_name = os.path.join(BASE_DIR, "data", "evaluation_test.db")
sqlite_url = f"sqlite:///{sqlite_file_name}"

engine = create_engine(sqlite_url)


def create_db_and_tables():
    """Creates database tables if they do not exist based on models."""
    SQLModel.metadata.create_all(engine)


def get_session():
    """Returns a new database session for database operations.

    Returns:
        Session: A SQLModel/SQLAlchemy session object.
    """
    return Session(engine)
