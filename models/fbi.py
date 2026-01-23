from sqlalchemy import create_engine, Column, Integer, String ,MetaData
from sqlalchemy.ext.declarative import declarative_base
from env import SCHEMA_NAME, DB_URL

SCHEMA_NAME = SCHEMA_NAME

metadata = MetaData(schema=SCHEMA_NAME)
engine = create_engine(DB_URL)

Base = declarative_base(metadata=metadata)
class FBIData(Base):
    __tablename__ = 'fbi_data'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, nullable=False)
    gender = Column(String, nullable=False)

