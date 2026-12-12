from sqlalchemy import Column, Date, Float, Integer, String, UniqueConstraint, create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

class Base(DeclarativeBase):
    pass

class CampaignDaily(Base):
    __tablename__ = "campaign_daily"
    id = Column(Integer, primary_key=True)
    customer_id = Column(String, nullable=False, index=True)
    campaign_id = Column(String, nullable=False, index=True)
    campaign_name = Column(String, default="")
    date = Column(Date, nullable=False, index=True)
    impressions = Column(Integer, nullable=False)
    clicks = Column(Integer, nullable=False)
    cost = Column(Float, nullable=False)
    conversions = Column(Float, nullable=False)
    conversion_value = Column(Float, default=0.0)
    __table_args__ = (UniqueConstraint("customer_id", "campaign_id", "date", name="uq_campaign_day"),)

def make_session_factory(url: str):
    kw = {"connect_args": {"check_same_thread": False}} if url.startswith("sqlite") else {}
    if url in ("sqlite://", "sqlite:///:memory:"):
        from sqlalchemy.pool import StaticPool
        kw["poolclass"] = StaticPool
    engine = create_engine(url, **kw)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)
