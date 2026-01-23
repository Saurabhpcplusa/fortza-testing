from sqlalchemy import create_engine, Column, Integer, String, DateTime,MetaData
from sqlalchemy import ForeignKey, Text, LargeBinary, CHAR, TypeDecorator
from sqlalchemy.dialects.postgresql import BIT
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from env import SCHEMA_NAME, DB_URL

engine = create_engine(DB_URL)
SCHEMA_NAME = SCHEMA_NAME
metadata = MetaData(schema=SCHEMA_NAME)

Base = declarative_base(metadata=metadata)

class AppUsers(Base):
    __tablename__ = 'app_users'

 
    id = Column(Integer, primary_key=True, autoincrement=True)
    first_name = Column(String)
    last_name = Column(String)
    sub = Column(String)
    email = Column(String)
    country = Column(String,nullable=True)
    company = Column(String, nullable=True)
    language = Column(String, nullable=True)
    zoneinfo = Column(String, nullable=True, default='')
    nickname = Column(String, nullable=True)
    picture = Column(String, nullable=True)
    gender = Column(String, nullable=True)
    phone_number = Column(String, nullable=True)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())

    # Relationship with Builds
    builds = relationship('Builds', back_populates='app_user')

    def to_dict(self):
        return {
            'id': self.id,
            'first_name': self.first_name,
            'last_name': self.last_name,
            "sub": self.sub,
            'email': self.email,
            "country":self.country,
            "company": self.company,
            "language": self.language,
            "zoneinfo": self.zoneinfo,
            "nickname": self.nickname,
            "picture": self.picture,
            "gender": self.gender,
            "phone_number": self.phone_number,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None
        }
class BuildLayers(Base):
    __tablename__ = 'build_layers'

    id = Column(Integer, primary_key=True)
    build_id = Column(Integer, ForeignKey('builds.id'), nullable=False)
    layer_id = Column(Integer, ForeignKey('fortza_layers.id'), nullable=False)
    weight = Column(Integer, nullable=True)
    is_fatal_active = Column(BIT, nullable=False)

    # Relationships
    build = relationship('Builds', back_populates='build_layers')
    layer = relationship('fortzaLayers', back_populates='build_layers')

class fortzaLayers(Base):
    __tablename__ = 'fortza_layers'

    id = Column(Integer, primary_key=True)
    layer_name = Column(String)
    details = Column(Text)
    is_fatal = Column(LargeBinary, nullable=False)

    # Relationship with BuildLayers
    build_layers = relationship('BuildLayers', back_populates='layer')

class Builds(Base):
    __tablename__ = 'builds'

    id = Column(Integer, primary_key=True)
    build_name = Column(String)
    app_user_id = Column(Integer, ForeignKey('app_users.id'), nullable=False)
    attached_json_string = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    token = Column(Text)
    # Relationships
    app_user = relationship('AppUsers', back_populates='builds')
    build_layers = relationship('BuildLayers', back_populates='build')



class BooleanBit(TypeDecorator):
    impl = CHAR

    def load_dialect_impl(self, dialect):
        return dialect.type_descriptor(BIT(1))

    def process_bind_param(self, value, dialect):
        if value is not None:
            return '1' if value else '0'
        return None

    def process_result_value(self, value, dialect):
        if value is not None:
            return value == '1'
        return None