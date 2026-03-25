"""Database configuration and setup for the evaluation framework.

This module handles the initialization of the SQLite database using SQLModel
and provides a session factory for database operations.
"""

import os
from sqlmodel import SQLModel, create_engine, Session
from .config import SQLITE_FILE_NAME

# SQLite database file
sqlite_url = f"sqlite:///{SQLITE_FILE_NAME}"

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
