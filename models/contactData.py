from sqlalchemy import create_engine, Column, Integer, String, MetaData
from sqlalchemy.ext.declarative import declarative_base
from env import SCHEMA_NAME, DB_URL

engine = create_engine(DB_URL)
SCHEMA_NAME = SCHEMA_NAME
metadata = MetaData(schema=SCHEMA_NAME)

Base = declarative_base(metadata=metadata)

class Industry(Base):
    __tablename__ = 'industries'
    id = Column(Integer, primary_key=True)
    industry_name = Column(String(255), nullable=False)

class CompanySize(Base):
    __tablename__ = 'company_sizes'
    id = Column(Integer, primary_key=True)
    size_range = Column(String(255), nullable=False)