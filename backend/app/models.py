import datetime
from sqlalchemy import Column, Integer, String, Text, Float, Date, DateTime
from .database import Base

class Scholarship(Base):
    __tablename__ = "scholarships"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    provider = Column(String(255), nullable=False)
    amount = Column(String(100), nullable=False)  # Textual representation, e.g., "$10,000"
    amount_value = Column(Float, default=0.0)      # Parsed float for numeric filtering and sorting
    deadline = Column(Date, nullable=True)         # Target application deadline
    location = Column(String(100), default="National") # e.g., "National" or state name
    education_level = Column(String(100), nullable=False) # High School, Undergraduate, Graduate
    category = Column(String(100), nullable=False)       # STEM, Merit-based, Need-based, Minority, etc.
    min_gpa = Column(Float, nullable=True)         # e.g., 3.0
    max_income = Column(Float, nullable=True)     # e.g., 50000.00 (income ceiling)
    description = Column(Text, nullable=True)
    eligibility_criteria = Column(Text, nullable=True)
    application_steps = Column(Text, nullable=True)
    required_documents = Column(Text, nullable=True)      # Comma or newline-separated documents
    source_url = Column(String(512), nullable=True)
    ai_summary = Column(Text, nullable=True)             # LLM summary of core details
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

class UserProfile(Base):
    __tablename__ = "user_profiles"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    education_level = Column(String(100), nullable=False) # High School, Undergraduate, Graduate
    gpa = Column(Float, default=0.0)
    field_of_study = Column(String(100), nullable=True)
    income = Column(Float, nullable=True)
    state = Column(String(100), default="National")
    interests = Column(String(255), nullable=True)         # Comma-separated list of interests/keywords
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
