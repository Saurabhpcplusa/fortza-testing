from sqlalchemy import ForeignKey, create_engine, Column, Integer, Text,Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import  relationship
from env import SCHEMA_NAME, DB_URL

engine = create_engine(DB_URL)
SCHEMA_NAME = SCHEMA_NAME

Base = declarative_base()


class PlanFeatures(Base):
    __tablename__ = "plan_features"
    __table_args__ = {'schema': SCHEMA_NAME}
    id = Column(Integer, primary_key=True)
    robusto =Column(Boolean)
    solido =Column(Boolean)
    vitale =Column(Boolean)
    sicuro =Column(Boolean)
    tenace =Column(Boolean)
    onore =Column(Boolean)
    determinato =Column(Boolean)
    constante =Column(Boolean)
    intenso =Column(Boolean)
    energico =Column(Boolean)
    description = Column(Text)
    info1 = Column(Text)
    info2 = Column(Text)
    info3 = Column(Text)


class PlanTypes(Base):
    __tablename__ = "plan_types"
    __table_args__ = {'schema': SCHEMA_NAME}
    id = Column(Integer, primary_key=True)
    name = Column(Text, nullable=False)
    price = Column(Text, nullable=False)
    trial = Column(Text)
    price_id = Column(Text, nullable=False)
    prod_id = Column(Text, nullable=False)
    features_id = Column(Integer, ForeignKey(f'{SCHEMA_NAME}.plan_features.id'))
    features = relationship("PlanFeatures", foreign_keys=[features_id])