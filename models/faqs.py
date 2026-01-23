from sqlalchemy import create_engine, Column, Integer, Text,Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.schema import MetaData
from env import SCHEMA_NAME, DB_URL

engine = create_engine(DB_URL)
SCHEMA_NAME = SCHEMA_NAME
metadata = MetaData(schema=SCHEMA_NAME)

Base = declarative_base(metadata=metadata)

class FAQ(Base):
    __tablename__ = 'faqs'
    __table_args__ = {'schema': SCHEMA_NAME}
    id = Column(Integer, primary_key=True)
    question = Column(Text)
    answer = Column(Text)
    is_list = Column(Boolean, default=False)

