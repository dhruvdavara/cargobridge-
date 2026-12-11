from datetime import datetime
from sqlalchemy import String,Integer,Float,DateTime,ForeignKey,Text
from sqlalchemy.orm import Mapped,mapped_column
from .db import Base
class User(Base):
    __tablename__="users"
    id:Mapped[int]=mapped_column(primary_key=True)
    name:Mapped[str]=mapped_column(String(120))
    email:Mapped[str]=mapped_column(String(180),unique=True,index=True)
    password:Mapped[str]=mapped_column(String(255))
    role:Mapped[str]=mapped_column(String(20),default="shipper")
    company:Mapped[str]=mapped_column(String(160),default="")
class Forwarder(Base):
    __tablename__="forwarders"
    id:Mapped[int]=mapped_column(primary_key=True)
    user_id:Mapped[int]=mapped_column(ForeignKey("users.id"),unique=True)
    company_name:Mapped[str]=mapped_column(String(180))
    description:Mapped[str]=mapped_column(Text,default="")
    modes:Mapped[str]=mapped_column(String(120),default="Sea, Air, Road")
    lanes:Mapped[str]=mapped_column(String(250),default="Worldwide")
    services:Mapped[str]=mapped_column(String(250),default="Customs clearance, Door-to-door")
    rating:Mapped[float]=mapped_column(Float,default=0)
class Shipment(Base):
    __tablename__="shipments"
    id:Mapped[int]=mapped_column(primary_key=True)
    reference:Mapped[str]=mapped_column(String(30),unique=True,index=True)
    owner_id:Mapped[int]=mapped_column(ForeignKey("users.id"))
    forwarder_id:Mapped[int|None]=mapped_column(ForeignKey("users.id"),nullable=True)
    title:Mapped[str]=mapped_column(String(180))
    origin:Mapped[str]=mapped_column(String(180))
    destination:Mapped[str]=mapped_column(String(180))
    mode:Mapped[str]=mapped_column(String(30),default="Sea")
    status:Mapped[str]=mapped_column(String(60),default="Quote requested")
    eta:Mapped[str]=mapped_column(String(60),default="To be confirmed")
    created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
class Quote(Base):
    __tablename__="quotes"
    id:Mapped[int]=mapped_column(primary_key=True)
    shipment_id:Mapped[int]=mapped_column(ForeignKey("shipments.id"))
    forwarder_id:Mapped[int]=mapped_column(ForeignKey("users.id"))
    price:Mapped[float]=mapped_column(Float)
    currency:Mapped[str]=mapped_column(String(8),default="USD")
    transit_days:Mapped[int]=mapped_column(Integer,default=0)
    notes:Mapped[str]=mapped_column(Text,default="")
    status:Mapped[str]=mapped_column(String(30),default="Pending")
class Message(Base):
    __tablename__="messages"
    id:Mapped[int]=mapped_column(primary_key=True)
    sender_id:Mapped[int]=mapped_column(ForeignKey("users.id"))
    receiver_id:Mapped[int]=mapped_column(ForeignKey("users.id"))
    body:Mapped[str]=mapped_column(Text)
    created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
class Document(Base):
    __tablename__="documents"
    id:Mapped[int]=mapped_column(primary_key=True)
    owner_id:Mapped[int]=mapped_column(ForeignKey("users.id"))
    filename:Mapped[str]=mapped_column(String(255))
    stored:Mapped[str]=mapped_column(String(255))
    created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
