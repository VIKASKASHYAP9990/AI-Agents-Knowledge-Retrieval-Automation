from pydantic import BaseModel, ConfigDict, Field
from datetime import date, datetime
from typing import Optional, List

# --- Scholarship Schemas ---

class ScholarshipBase(BaseModel):
    title: str
    provider: str
    amount: str
    amount_value: float = 0.0
    deadline: Optional[date] = None
    location: str = "National"
    education_level: str
    category: str
    min_gpa: Optional[float] = None
    max_income: Optional[float] = None
    description: Optional[str] = None
    eligibility_criteria: Optional[str] = None
    application_steps: Optional[str] = None
    required_documents: Optional[str] = None
    source_url: Optional[str] = None
    ai_summary: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)

class ScholarshipCreate(ScholarshipBase):
    pass

class ScholarshipResponse(ScholarshipBase):
    id: int
    created_at: datetime


# --- User Profile Schemas ---

class UserProfileBase(BaseModel):
    name: str
    education_level: str
    gpa: float = 0.0
    field_of_study: Optional[str] = None
    income: Optional[float] = None
    state: str = "National"
    interests: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)

class UserProfileCreate(UserProfileBase):
    pass

class UserProfileResponse(UserProfileBase):
    id: int
    created_at: datetime


# --- Ingest & Recommendation Request / Response ---

class IngestTextRequest(BaseModel):
    raw_text: str
    source_url: Optional[str] = None

class IngestTextResponse(BaseModel):
    success: bool
    parsed_scholarship: Optional[ScholarshipBase] = None
    message: str

class RecommendationResponse(BaseModel):
    scholarship: ScholarshipResponse
    match_score: int = Field(..., ge=0, le=100) # Match score percentage (0-100)
    match_rationale: str                        # AI explanation of why this matches
    action_steps: List[str]                     # AI personalized action checklist

class RecommendationList(BaseModel):
    user_profile: UserProfileBase
    recommendations: List[RecommendationResponse]


# --- Analytics Schemas ---

class CategoryStat(BaseModel):
    category: str
    count: int
    total_funding: float

class EducationStat(BaseModel):
    level: str
    count: int

class UpcomingDeadline(BaseModel):
    id: int
    title: str
    deadline: date
    days_remaining: int

class DashboardAnalytics(BaseModel):
    total_count: int
    total_funding: float
    average_amount: float
    category_distribution: List[CategoryStat]
    education_distribution: List[EducationStat]
    upcoming_deadlines: List[UpcomingDeadline]
