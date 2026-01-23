from sqlalchemy import create_engine, Column, Integer, String, Date,DateTime,MetaData, UniqueConstraint, TIMESTAMP, func
from sqlalchemy import Float, Boolean, ForeignKey, CheckConstraint, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from sqlalchemy.schema import Sequence
from datetime import datetime
from env import SCHEMA_NAME, DB_URL

engine = create_engine(DB_URL)
SCHEMA_NAME = SCHEMA_NAME
metadata = MetaData(schema=SCHEMA_NAME)

Base = declarative_base(metadata=metadata)

class SalesforceBuild(Base):
    __tablename__ = 'salesforce_builds'

    id = Column(Integer, primary_key=True)  # New primary key
    org_id = Column(String(255), ForeignKey(f'{SCHEMA_NAME}.salesforce_users.org_id'))
    build_id = Column(Integer, ForeignKey(f'{SCHEMA_NAME}.builds.id'))


class SalesforceUser(Base):
    __tablename__ = 'salesforce_users'
    id = Column(Integer, primary_key=True)
    org_id = Column(String)
    token = Column(String)
    client_id = Column(String(255))
    client_secret = Column(String(255))
    org_url = Column(String(255))


# User class
class User(Base):
    __tablename__ = 'users'

    id = Column(Integer, primary_key=True, autoincrement=True)
    email = Column(String, nullable=True)

    # Relationships
    messages = relationship("Message", back_populates="user")

class Message(Base):
    __tablename__ = 'messages'

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey(f'{SCHEMA_NAME}.users.id'), nullable=False)
    message = Column(Text, nullable=False)
    created_at = Column(DateTime, default=func.current_timestamp())
    name = Column(String, nullable=True)
    company = Column(String, nullable=True)
    phone = Column(String, nullable=True)
    form_type = Column(String, nullable=True)
    industry = Column(String, nullable=True)
    companysize = Column(String, nullable=True)

    # Relationships
    user = relationship("User", back_populates="messages")

# UserInput class
class UserInput(Base):
    __tablename__ = 'user_input'

    id = Column(Integer, primary_key=True)
    date = Column(DateTime, default=datetime.now())
    customer_name = Column(String)
    email = Column(String)
    zip_code = Column(String)
    order_date = Column(Date)
    salesperson_name = Column(String)
    cust_street = Column(String)
    cust_state = Column(String)
    cust_city = Column(String)
    dealer_name = Column(String)
    wireless_package = Column(String)
    Tntype = Column(String)
    Autopay = Column(String)
    devicename = Column(String)
    devicetype = Column(String)
    store_number = Column(String)
    gender = Column(String)  # New column for gender
    layer_details = relationship("LayerDetails", back_populates="user_input")

# LayerDetails class
class LayerDetails(Base):
    __tablename__ = 'layer_details'

    id = Column(Integer, primary_key=True, autoincrement=True)
    layer_name = Column(String(255), nullable=False)
    fatal = Column(Boolean)
    weight = Column(Float)
    fraud_score = Column(Float)
    reason = Column(Text)
    summary = Column(Text)
    user_id = Column(Integer, ForeignKey('{}.user_input.id'.format(SCHEMA_NAME)))
    __table_args__ = (
        CheckConstraint('weight >= 0 AND weight <= 100', name='weight_check'),
        CheckConstraint('fraud_score >= 0 AND fraud_score <= 0.95', name='fraud_score_check'),
    )

    user_input = relationship("UserInput", back_populates="layer_details")
    

class UserDashboardReport(Base):
    __tablename__ = 'user_dashboard_report'

    id = Column(Integer, primary_key=True, autoincrement=True)
    email = Column(String(255), nullable=False)
    includechart = Column(Boolean, nullable=True)
    templateid = Column(String(50), nullable=False)
    timeframe = Column(String(50), nullable=True)
    created_at = Column(DateTime, default=datetime.now())
    updated_at = Column(DateTime, default=datetime.now(), onupdate=datetime.now())
    orderindex = Column(Integer, nullable=True)

    # Relationship with Builds

    def to_dict(self):
        return {
            'id': self.id,
            'email': self.email,
            'includechart': self.includechart,
            'templateid': self.templateid,
            'timeframe': self.timeframe,
            'created_at':self.created_at,
            'updated_at':self.updated_at
        }
    __table_args__ = (
        UniqueConstraint('email', 'templateid', name='unique_email_templateid'),
    )


class UserDashboardReportList(Base):
    __tablename__ = 'report_templates'

    id = Column(Integer, primary_key=True, autoincrement=True)
    chart_name = Column(String(255), nullable=False)

    # Relationship with Builds

    def to_dict(self):
        return {
            'id': self.id,
            'chart_name': self.chart_name
        }
        
    
class QuotaNotification(Base):
    __tablename__ = 'quota_notifications'

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_email = Column(String(255), nullable=False, unique=True)
    notification_date = Column(Date, nullable=False)
    created_at = Column(TIMESTAMP, server_default=func.now())
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())

class Build(Base):
    __tablename__ = 'builds'
    id = Column(Integer, Sequence('builds_id_seq', schema=SCHEMA_NAME), primary_key=True)
    build_name = Column(String(255), nullable=False, unique=True)  # Index and unique constraint handled here
    app_user_id = Column(Integer, ForeignKey(f'{SCHEMA_NAME}.app_users.id'), nullable=True)
    attached_json_string = Column(Text)
    created_at = Column(TIMESTAMP, default='CURRENT_TIMESTAMP')
    updated_at = Column(TIMESTAMP, default='CURRENT_TIMESTAMP')
    token = Column(Text)
