import os
import logging
from contextlib import asynccontextmanager
from typing import List, Optional
from datetime import date, datetime

from fastapi import FastAPI, Depends, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_, func

from .config import settings
from .database import engine, Base, SessionLocal, get_db
from .models import Scholarship, UserProfile
from .schemas import (
    ScholarshipBase, ScholarshipResponse, ScholarshipCreate,
    UserProfileBase, UserProfileCreate, UserProfileResponse,
    IngestTextRequest, IngestTextResponse,
    RecommendationResponse, RecommendationList,
    DashboardAnalytics, CategoryStat, EducationStat, UpcomingDeadline
)
from .ai_service import parse_unstructured_text, generate_ai_recommendations
from .ingest import seed_scholarships, ingest_from_url

# Configure logger
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("main")

# Define lifespan event handler
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing database...")
    # Create SQLite database tables if they do not exist
    Base.metadata.create_all(bind=engine)
    
    # Run the database seeder to load sample scholarships
    logger.info("Running database seeder...")
    db = SessionLocal()
    try:
        seed_scholarships(db)
    finally:
        db.close()
        
    yield
    logger.info("Shutting down...")

# Instantiate FastAPI app
app = FastAPI(
    title="AI Scholarship Finder API",
    description="Backend services for parsing public scholarship data and matching candidates using AI.",
    version="1.0.0",
    lifespan=lifespan
)

# Enable CORS for frontend flexibility
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- REST API Routing ---

# 1. GET /api/health
@app.get("/api/health", tags=["System"])
def health_check():
    return {
        "status": "healthy", 
        "gemini_active": bool(settings.GEMINI_API_KEY),
        "timestamp": datetime.utcnow().isoformat()
    }


# 2. GET /api/scholarships (Search & Filters)
@app.get("/api/scholarships", response_model=List[ScholarshipResponse], tags=["Scholarships"])
def get_scholarships(
    search: Optional[str] = Query(None, description="Search by title, provider, or description"),
    education_level: Optional[str] = Query(None, description="Filter by: High School, Undergraduate, Graduate"),
    category: Optional[str] = Query(None, description="Filter by: STEM, Need-based, Merit-based, Minority"),
    location: Optional[str] = Query(None, description="Filter by state or 'National'"),
    min_amount: Optional[float] = Query(None, description="Minimum scholarship amount"),
    max_income: Optional[float] = Query(None, description="Maximum household income ceiling candidate qualifies under"),
    db: Session = Depends(get_db)
):
    query = db.query(Scholarship)
    
    # Search Filter
    if search:
        search_filter = f"%{search}%"
        query = query.filter(
            or_(
                Scholarship.title.ilike(search_filter),
                Scholarship.provider.ilike(search_filter),
                Scholarship.description.ilike(search_filter)
            )
        )
        
    # Categorical Filters
    if education_level:
        query = query.filter(Scholarship.education_level == education_level)
    if category:
        query = query.filter(Scholarship.category == category)
    if location:
        # Match specific location or "National" scholarships open to all
        query = query.filter(or_(Scholarship.location == location, Scholarship.location == "National"))
        
    # Numeric filters
    if min_amount:
        query = query.filter(Scholarship.amount_value >= min_amount)
    if max_income:
        # If student's income is X, they only qualify if scholarship max_income is null OR max_income >= X
        query = query.filter(or_(Scholarship.max_income == None, Scholarship.max_income >= max_income))

    # Return ordered by deadline (soonest first)
    return query.order_by(Scholarship.deadline.asc().nullslast()).all()


# 3. GET /api/scholarships/{id} (Single Details)
@app.get("/api/scholarships/{id}", response_model=ScholarshipResponse, tags=["Scholarships"])
def get_scholarship(id: int, db: Session = Depends(get_db)):
    scholarship = db.query(Scholarship).filter(Scholarship.id == id).first()
    if not scholarship:
        raise HTTPException(status_code=404, detail="Scholarship not found")
    return scholarship


# 4. POST /api/scholarships (Manual Add)
@app.post("/api/scholarships", response_model=ScholarshipResponse, status_code=status.HTTP_201_CREATED, tags=["Scholarships"])
def create_scholarship(scholarship: ScholarshipCreate, db: Session = Depends(get_db)):
    db_scholarship = Scholarship(**scholarship.model_dump())
    db.add(db_scholarship)
    db.commit()
    db.refresh(db_scholarship)
    return db_scholarship


# 5. POST /api/scholarships/ingest-text (AI extraction)
@app.post("/api/scholarships/ingest-text", response_model=IngestTextResponse, tags=["AI Services"])
async def ingest_unstructured_scholarship(
    payload: IngestTextRequest, 
    save: bool = Query(True, description="Save to database immediately if true"),
    db: Session = Depends(get_db)
):
    try:
        # Check if user passed a URL or raw text
        raw_content = payload.raw_text.strip()
        url = payload.source_url
        
        # Simple URL detection
        if raw_content.startswith("http://") or raw_content.startswith("https://"):
            url = raw_content
            # Fetch webpage and clean text
            parsed_data = await ingest_from_url(url)
        else:
            # Parse the unstructured text directly
            parsed_data = await parse_unstructured_text(raw_content, source_url=url)
            
        if save and parsed_data:
            # Save to database
            db_scholarship = Scholarship(**parsed_data.model_dump())
            db.add(db_scholarship)
            db.commit()
            db.refresh(db_scholarship)
            
            # Return response mapping to schema
            response_schema = ScholarshipBase.model_validate(db_scholarship)
            return IngestTextResponse(
                success=True,
                parsed_scholarship=response_schema,
                message=f"Scholarship '{db_scholarship.title}' successfully analyzed by Gemini and saved to database."
            )
        
        return IngestTextResponse(
            success=True,
            parsed_scholarship=parsed_data,
            message="Scholarship successfully analyzed by Gemini (not saved to database)."
        )
        
    except Exception as e:
        logger.error(f"Failed to ingest unstructured text: {e}")
        raise HTTPException(
            status_code=500, 
            detail=f"AI Ingestion failed: {str(e)}"
        )


# 6. DELETE /api/scholarships/{id}
@app.delete("/api/scholarships/{id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Scholarships"])
def delete_scholarship(id: int, db: Session = Depends(get_db)):
    scholarship = db.query(Scholarship).filter(Scholarship.id == id).first()
    if not scholarship:
        raise HTTPException(status_code=404, detail="Scholarship not found")
    db.delete(scholarship)
    db.commit()
    return None


# 7. POST /api/recommendations (Personalized Matcher)
@app.post("/api/recommendations", response_model=RecommendationList, tags=["AI Services"])
async def get_recommendations(profile: UserProfileBase, db: Session = Depends(get_db)):
    # Retrieve all scholarships from DB
    scholarships = db.query(Scholarship).all()
    if not scholarships:
        return RecommendationList(user_profile=profile, recommendations=[])

    # Dynamic pre-filtering logic:
    # We pre-filter items in python to optimize Gemini token cost and speed.
    # Exclude scholarships if:
    # 1. User GPA is below required minimum GPA (if GPA is set)
    # 2. Family income is higher than the scholarship ceiling (if ceiling is set)
    candidates = []
    for s in scholarships:
        # Check GPA constraint
        if s.min_gpa is not None and profile.gpa < s.min_gpa:
            continue
        # Check Income constraint
        if s.max_income is not None and profile.income is not None and profile.income > s.max_income:
            continue
        # Check State restriction (if state-specific scholarship)
        if s.location != "National" and profile.state and profile.state.lower() != s.location.lower():
            continue
            
        # Matches core boundaries, serialize to dictionary for the AI service
        candidates.append({
            "id": s.id,
            "title": s.title,
            "provider": s.provider,
            "amount": s.amount,
            "amount_value": s.amount_value,
            "deadline": s.deadline.isoformat() if s.deadline else None,
            "location": s.location,
            "education_level": s.education_level,
            "category": s.category,
            "min_gpa": s.min_gpa,
            "max_income": s.max_income,
            "eligibility_criteria": s.eligibility_criteria,
            "required_documents": s.required_documents
        })

    # If no candidates passed pre-filtering, return empty
    if not candidates:
        return RecommendationList(user_profile=profile, recommendations=[])

    # Convert user profile to dict
    user_profile_dict = profile.model_dump()
    
    # Process recommendations using Gemini or mock engine (limited to top 6 candidates for prompt optimization)
    # If there are many, we take the top 6 based on numeric matches
    top_candidates = candidates[:6]
    
    try:
        ai_matches = await generate_ai_recommendations(user_profile_dict, top_candidates)
        
        # Resolve DB model mappings for the output
        recommendation_responses = []
        for match in ai_matches:
            db_scholarship = db.query(Scholarship).filter(Scholarship.id == match["scholarship"]["id"]).first()
            if db_scholarship:
                # Wrap in Pydantic response schema
                resp = ScholarshipResponse.model_validate(db_scholarship)
                recommendation_responses.append(
                    RecommendationResponse(
                        scholarship=resp,
                        match_score=match["match_score"],
                        match_rationale=match["match_rationale"],
                        action_steps=match["action_steps"]
                    )
                )
        
        # Sort recommendations by match score
        recommendation_responses.sort(key=lambda x: x.match_score, reverse=True)
        return RecommendationList(user_profile=profile, recommendations=recommendation_responses)
        
    except Exception as e:
        logger.error(f"AI recommendation failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate recommendations: {str(e)}"
        )


# 8. GET /api/analytics (Dashboard Statistics)
@app.get("/api/analytics", response_model=DashboardAnalytics, tags=["Analytics"])
def get_analytics(db: Session = Depends(get_db)):
    # Total count
    total_count = db.query(Scholarship).count()
    if total_count == 0:
        return DashboardAnalytics(
            total_count=0, total_funding=0.0, average_amount=0.0,
            category_distribution=[], education_distribution=[], upcoming_deadlines=[]
        )

    # Total Funding Available
    total_funding = db.query(func.sum(Scholarship.amount_value)).scalar() or 0.0
    
    # Average Amount
    average_amount = db.query(func.avg(Scholarship.amount_value)).scalar() or 0.0

    # Category distribution
    categories = db.query(
        Scholarship.category,
        func.count(Scholarship.id),
        func.sum(Scholarship.amount_value)
    ).group_by(Scholarship.category).all()
    
    category_stats = [
        CategoryStat(category=cat, count=cnt, total_funding=float(fund or 0.0))
        for cat, cnt, fund in categories
    ]

    # Education level distribution
    education = db.query(
        Scholarship.education_level,
        func.count(Scholarship.id)
    ).group_by(Scholarship.education_level).all()
    
    education_stats = [
        EducationStat(level=lvl, count=cnt)
        for lvl, cnt in education
    ]

    # Upcoming Deadlines
    today = date.today()
    upcoming = db.query(Scholarship).filter(Scholarship.deadline >= today).order_by(Scholarship.deadline.asc()).limit(5).all()
    
    deadline_stats = []
    for s in upcoming:
        days_rem = (s.deadline - today).days
        deadline_stats.append(
            UpcomingDeadline(
                id=s.id,
                title=s.title,
                deadline=s.deadline,
                days_remaining=days_rem
            )
        )

    return DashboardAnalytics(
        total_count=total_count,
        total_funding=float(total_funding),
        average_amount=float(average_amount),
        category_distribution=category_stats,
        education_distribution=education_stats,
        upcoming_deadlines=deadline_stats
    )


# --- SPA Frontend Mounting ---

# Resolve frontend absolute paths
base_dir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
frontend_dir = os.path.join(base_dir, "frontend")

if os.path.exists(frontend_dir):
    # Mount files like app.js, styles.css under static root paths
    app.mount("/frontend", StaticFiles(directory=frontend_dir), name="frontend")
    
    # Route `/` to index.html
    @app.get("/")
    def read_root():
        index_path = os.path.join(frontend_dir, "index.html")
        if os.path.exists(index_path):
            return FileResponse(index_path)
        return {"message": "Welcome to AI Scholarship Finder API. Frontend index.html not found."}
else:
    @app.get("/")
    def read_root():
        return {
            "message": "Welcome to AI Scholarship Finder API. Please serve the frontend separately or create a 'frontend' directory."
        }
