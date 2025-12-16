from abc import ABC
from typing import List, Optional, TypeVar, Generic, Type, Dict, Any

from sqlalchemy import and_, or_, desc, asc
from sqlalchemy.orm import Session

from ..models.session import get_session, session_scope

T = TypeVar('T')


class BaseRepository(Generic[T], ABC):
    """Base repository class with common CRUD operations"""

    def __init__(self, model_class: Type[T], session: Session = None):
        self.model_class = model_class
        self._session = session

    @property
    def session(self) -> Session:
        """Get database session"""
        if self._session:
            return self._session
        return get_session()

    def create(self, **kwargs) -> T:
        """Create a new record"""
        with session_scope() as session:
            instance = self.model_class(**kwargs)
            session.add(instance)
            session.commit()
            session.refresh(instance)
            # Expunge to detach from session to avoid session issues
            session.expunge(instance)
            return instance

    def get_by_id(self, id: int) -> Optional[T]:
        """Get record by ID"""
        return self.session.query(self.model_class).filter(
            self.model_class.id == id
        ).first()

    def get_all(self, limit: int = None, offset: int = 0) -> List[T]:
        """Get all records with optional pagination"""
        query = self.session.query(self.model_class).offset(offset)
        if limit:
            query = query.limit(limit)
        return query.all()

    def get_by_field(self, field_name: str, value: Any) -> Optional[T]:
        """Get record by a specific field"""
        return self.session.query(self.model_class).filter(
            getattr(self.model_class, field_name) == value
        ).first()

    def get_many_by_field(self, field_name: str, value: Any, limit: int = None) -> List[T]:
        """Get multiple records by a specific field"""
        query = self.session.query(self.model_class).filter(
            getattr(self.model_class, field_name) == value
        )
        if limit:
            query = query.limit(limit)
        return query.all()

    def update(self, id: int, **kwargs) -> Optional[T]:
        """Update record by ID"""
        with session_scope() as session:
            instance = session.query(self.model_class).filter(
                self.model_class.id == id
            ).first()

            if instance:
                for key, value in kwargs.items():
                    if hasattr(instance, key):
                        setattr(instance, key, value)
                session.flush()
                session.refresh(instance)
                return instance
            return None

    def delete(self, id: int) -> bool:
        """Delete record by ID"""
        with session_scope() as session:
            instance = session.query(self.model_class).filter(
                self.model_class.id == id
            ).first()

            if instance:
                session.delete(instance)
                return True
            return False

    def delete_by_field(self, field_name: str, value: Any) -> int:
        """Delete records by field value, returns number of deleted records"""
        with session_scope() as session:
            deleted_count = session.query(self.model_class).filter(
                getattr(self.model_class, field_name) == value
            ).delete()
            return deleted_count

    def count(self) -> int:
        """Get total count of records"""
        return self.session.query(self.model_class).count()

    def count_by_field(self, field_name: str, value: Any) -> int:
        """Get count of records by field value"""
        return self.session.query(self.model_class).filter(
            getattr(self.model_class, field_name) == value
        ).count()

    def exists(self, id: int) -> bool:
        """Check if record exists by ID"""
        return self.session.query(self.model_class).filter(
            self.model_class.id == id
        ).first() is not None

    def exists_by_field(self, field_name: str, value: Any) -> bool:
        """Check if record exists by field value"""
        return self.session.query(self.model_class).filter(
            getattr(self.model_class, field_name) == value
        ).first() is not None

    def bulk_create(self, records: List[Dict[str, Any]]) -> List[T]:
        """Create multiple records in bulk"""
        with session_scope() as session:
            instances = [self.model_class(**record) for record in records]
            session.add_all(instances)
            session.flush()
            for instance in instances:
                session.refresh(instance)
            return instances

    def get_or_create(self, defaults: Dict[str, Any] = None, **kwargs) -> tuple[T, bool]:
        """Get existing record or create new one"""
        with session_scope() as session:
            instance = session.query(self.model_class).filter_by(**kwargs).first()

            if instance:
                return instance, False
            else:
                params = kwargs.copy()
                if defaults:
                    params.update(defaults)
                instance = self.model_class(**params)
                session.add(instance)
                session.flush()
                session.refresh(instance)
                return instance, True

    def filter_by_conditions(self, conditions: List[Dict[str, Any]],
                             conjunction: str = 'AND',
                             order_by: str = None,
                             limit: int = None) -> List[T]:
        """Filter records by multiple conditions"""
        query = self.session.query(self.model_class)

        if conditions:
            filters = []
            for condition in conditions:
                field = condition.get('field')
                operator = condition.get('operator', 'eq')
                value = condition.get('value')

                if hasattr(self.model_class, field):
                    column = getattr(self.model_class, field)

                    if operator == 'eq':
                        filters.append(column == value)
                    elif operator == 'ne':
                        filters.append(column != value)
                    elif operator == 'lt':
                        filters.append(column < value)
                    elif operator == 'le':
                        filters.append(column <= value)
                    elif operator == 'gt':
                        filters.append(column > value)
                    elif operator == 'ge':
                        filters.append(column >= value)
                    elif operator == 'like':
                        filters.append(column.like(f"%{value}%"))
                    elif operator == 'ilike':
                        filters.append(column.ilike(f"%{value}%"))
                    elif operator == 'in':
                        filters.append(column.in_(value))

            if filters:
                if conjunction.upper() == 'OR':
                    query = query.filter(or_(*filters))
                else:
                    query = query.filter(and_(*filters))

        # Apply ordering
        if order_by:
            if order_by.startswith('-'):
                field_name = order_by[1:]
                if hasattr(self.model_class, field_name):
                    query = query.order_by(desc(getattr(self.model_class, field_name)))
            else:
                if hasattr(self.model_class, order_by):
                    query = query.order_by(asc(getattr(self.model_class, order_by)))

        # Apply limit
        if limit:
            query = query.limit(limit)

        return query.all()
