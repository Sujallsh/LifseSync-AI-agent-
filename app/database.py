from sqlalchemy import create_engine 
from sqlalchemy.orm import sessionmaker, DeclarativeBase

#Database file path
SQLALCHEMY_DATABASE_URL = "sqlite:///./smartlife.db"

#Initializing database engine 
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread":False}
)

Sessionlocal = sessionmaker(autocommit =False, autoflush = False , blind=engine )

#Base class for database models

class Base(DeclarativeBase):
    pass

#dependency hwlper for fastapi routes 
def get_db():
    db = Sessionlocal()
    try:
        yield db
    finally:
        db.close()