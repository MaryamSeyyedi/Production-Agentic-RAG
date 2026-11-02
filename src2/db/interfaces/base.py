from typing import Dict, List, Optional, ContextManager, Any
from abc import ABC, abstractmethod
from sqlalchemy.orm import Session


class BaseDatabase(ABC):
    """base class for database operations"""
    
    @abstractmethod
    def startup(self) -> None:
        """initialize the db connection"""
    
    @abstractmethod
    def teardown(self) -> None:
        """close the db connection"""
        
    @abstractmethod
    def get_session(self) -> ContextManager[Session]:
        """get a db session"""
        

class BaseRepository(ABC):
    """base repository pattern for data access"""
    
    def __init__(self, session: Session) -> None:
        self.session = session
    
    @abstractmethod
    def create(self, data: Dict[str, Any]) -> Any:
        """create a new record"""
        
    @abstractmethod
    def delete(self, record_id: Any) -> bool:
        """delete record by id"""
        
    @abstractmethod
    def get_by_id(self, record_id: Any) -> Optional[Any]:
        """get a record by id"""
        
    @abstractmethod
    def update(self, record_id: Any, data: Dict[str, Any]) -> Optional[Any]:
        """update a record by id"""
        
    @abstractmethod
    def list(self, limit: int = 100, offset: int = 0) -> List[Any]:
        """list of records with pagination"""