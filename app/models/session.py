import os
from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, scoped_session
from sqlalchemy.pool import StaticPool

from .base_model import Base
from ..config.config import settings


class DatabaseManager:
    def __init__(self, database_url: str = None):
        if database_url is None:
            # Default to SQLite database
            database_url = os.getenv('DATABASE_URL', f'sqlite:///{settings.DATABASE_PATH}')

        # Configure engine based on database type
        if database_url.startswith('sqlite'):
            self.engine = create_engine(
                database_url,
                connect_args={"check_same_thread": False},
                poolclass=StaticPool,
                echo=True
            )
        else:
            self.engine = create_engine(
                database_url,
                echo=True
            )

        # Create session factory
        self.SessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=self.engine
        )

        # Create scoped session for thread safety
        self.ScopedSession = scoped_session(self.SessionLocal)

    def create_tables(self):
        """Create all database tables"""
        Base.metadata.create_all(bind=self.engine)

    def drop_tables(self):
        """Drop all database tables"""
        Base.metadata.drop_all(bind=self.engine)

    def get_session(self):
        """Get a new database session"""
        return self.SessionLocal()

    def get_scoped_session(self):
        """Get a scoped session (thread-safe)"""
        return self.ScopedSession()

    @contextmanager
    def session_scope(self) -> Generator:
        """Provide a transactional scope around a series of operations"""
        session = self.get_session()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def close_connection(self):
        """Close database connections"""
        self.ScopedSession.remove()
        self.engine.dispose()


# Global database manager instance
db_manager = DatabaseManager()


# Convenience functions

def get_session():
    """Get a new database session"""
    return db_manager.get_session()


def session_scope():
    """Get session scope context manager"""
    return db_manager.session_scope()


def init_database():
    """Initialize database tables"""
    db_manager.create_tables()


def reset_database():
    """Reset database - drop and recreate all tables"""
    db_manager.drop_tables()
    db_manager.create_tables()
