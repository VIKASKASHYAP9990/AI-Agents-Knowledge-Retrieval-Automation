import json
import logging
from typing import List, Dict, Any, Optional
from datetime import date
from pydantic import BaseModel, Field

import google.generativeai as genai
from .config import settings
from .schemas import ScholarshipBase, RecommendationResponse

logger = logging.getLogger("ai_service")
logging.basicConfig(level=logging.INFO)

# Define a Pydantic model for Gemini structured JSON output for scholarship extraction
class CleanedScholarshipAI(BaseModel):
    title: str = Field(description="Name of the scholarship")
    provider: str = Field(description="Organization providing the scholarship")
    amount: str = Field(description="Human readable amount, e.g. $10,000 / Yr or Full Tuition")
    amount_value: float = Field(description="Numeric value of the scholarship amount. If full tuition, estimate e.g. 25000")
    deadline: Optional[str] = Field(description="Deadline in YYYY-MM-DD format. Use null if not found")
    location: str = Field(description="State restriction (e.g., 'California') or 'National' if open to all states")
    education_level: str = Field(description="Target student level: 'High School', 'Undergraduate', or 'Graduate'")
    category: str = Field(description="Main category: 'STEM', 'Merit-based', 'Need-based', or 'Minority'")
    min_gpa: Optional[float] = Field(description="Minimum GPA required. Use null if none")
    max_income: Optional[float] = Field(description="Maximum family income limit. Use null if none")
    description: str = Field(description="A short 2-3 sentence overview of the scholarship")
    eligibility_criteria: str = Field(description="Bullet points of who can apply")
    application_steps: str = Field(description="Numbered step-by-step instructions on how to apply")
    required_documents: str = Field(description="Comma-separated list of required documents (e.g. Resume, Transcripts, Essay)")
    ai_summary: str = Field(description="A concise executive summary of this scholarship highlighting key facts")

# Define a Pydantic model for recommendation analysis of a single scholarship
class MatchAnalysisAI(BaseModel):
    scholarship_id: int
    match_score: int = Field(description="Match percentage between 0 and 100")
    match_rationale: str = Field(description="Detailed rationale on why this matches the student's profile, including pros and cons")
    action_steps: List[str] = Field(description="3-4 checklist items specifically tailored to the student for applying to this scholarship")

class RecommendationsAIList(BaseModel):
    matches: List[MatchAnalysisAI]


def get_gemini_client():
    """Configures and returns the genai module if the API key is set."""
    if not settings.GEMINI_API_KEY:
        logger.warning("GEMINI_API_KEY is not set. Using Mock AI service.")
        return None
    try:
        genai.configure(api_key=settings.GEMINI_API_KEY)
        return genai
    except Exception as e:
        logger.error(f"Failed to configure Gemini client: {e}")
        return None


async def parse_unstructured_text(raw_text: str, source_url: Optional[str] = None) -> ScholarshipBase:
    """
    Uses Gemini structured output to transform messy text (e.g. scraped HTML, paste)
    into our structured database schema.
    """
    ai_client = get_gemini_client()
    
    if not ai_client:
        return get_mock_parsed_scholarship(raw_text, source_url)

    prompt = f"""
    You are an expert AI data engineer specializing in academic funding. 
    Analyze the unstructured raw text below about a scholarship and extract it into the requested JSON schema.
    
    Make sure to:
    1. Parse the amount and provide a numeric value in `amount_value` (e.g. for '$10,000 one-time' return 10000).
    2. Format the deadline strictly as YYYY-MM-DD. If only a month is mentioned (e.g., 'October 2026'), use the last day of that month (e.g. '2026-10-31').
    3. Categorize education_level strictly into one of: 'High School', 'Undergraduate', 'Graduate'.
    4. Categorize category strictly into one of: 'STEM', 'Merit-based', 'Need-based', 'Minority'.
    5. Keep eligibility, steps, and required documents structured as clear readable text.
    
    RAW SCHOLARSHIP TEXT:
    ---
    {raw_text}
    ---
    """

    try:
        model = ai_client.GenerativeModel("gemini-2.5-flash")
        
        # Call model with structured schema constraint
        response = model.generate_content(
            prompt,
            generation_config=ai_client.types.GenerationConfig(
                response_mime_type="application/json",
                response_schema=CleanedScholarshipAI
            )
        )
        
        # Parse the JSON response
        data = json.loads(response.text)
        
        # Parse date from string
        parsed_deadline = None
        if data.get("deadline"):
            try:
                parsed_deadline = date.fromisoformat(data["deadline"])
            except ValueError:
                pass
                
        return ScholarshipBase(
            title=data.get("title", "Unknown Scholarship"),
            provider=data.get("provider", "Unknown Provider"),
            amount=data.get("amount", "TBD"),
            amount_value=float(data.get("amount_value", 0.0)),
            deadline=parsed_deadline,
            location=data.get("location", "National"),
            education_level=data.get("education_level", "Undergraduate"),
            category=data.get("category", "STEM"),
            min_gpa=data.get("min_gpa"),
            max_income=data.get("max_income"),
            description=data.get("description"),
            eligibility_criteria=data.get("eligibility_criteria"),
            application_steps=data.get("application_steps"),
            required_documents=data.get("required_documents"),
            source_url=source_url,
            ai_summary=data.get("ai_summary")
        )
    except Exception as e:
        logger.error(f"Gemini API error during parsing: {e}. Falling back to rule-based parser.")
        return get_mock_parsed_scholarship(raw_text, source_url)


async def generate_ai_recommendations(user_profile: Dict[str, Any], scholarships: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Takes a user profile and list of scholarship candidates, calls Gemini to evaluate
    and generate match scores, justifications, and personalized checklist steps.
    """
    ai_client = get_gemini_client()
    
    if not ai_client:
        return get_mock_recommendations(user_profile, scholarships)

    # Format data for prompt
    scholarships_input = []
    for s in scholarships:
        scholarships_input.append({
            "id": s["id"],
            "title": s["title"],
            "provider": s["provider"],
            "amount": s["amount"],
            "category": s["category"],
            "education_level": s["education_level"],
            "location": s["location"],
            "min_gpa": s.get("min_gpa"),
            "max_income": s.get("max_income"),
            "eligibility_criteria": s.get("eligibility_criteria", "")
        })

    prompt = f"""
    You are an academic advisor AI helping a student match with relevant scholarships.
    Below is the student's profile, followed by a list of available scholarships.
    
    For each scholarship, evaluate how well the student fits. Provide:
    1. A match score (0 to 100) based on GPA, income, location, education level, and interests.
    2. A personalized match rationale explaining why they qualify, noting any strong matches (e.g. GPA fits perfectly) or potential warnings (e.g., requires state residency or essays).
    3. Action steps: A bulleted list of 3-4 steps the student should take specifically for this application.
    
    STUDENT PROFILE:
    - Name: {user_profile.get("name", "Student")}
    - Education Level: {user_profile.get("education_level")}
    - GPA: {user_profile.get("gpa")}
    - Field of Study: {user_profile.get("field_of_study")}
    - Annual Household Income: ${user_profile.get("income", "N/A")}
    - State of Residence: {user_profile.get("state")}
    - Interests/Keywords: {user_profile.get("interests")}
    
    AVAILABLE SCHOLARSHIPS:
    {json.dumps(scholarships_input, indent=2)}
    
    Return the response strictly matching the requested recommendations schema.
    """

    try:
        model = ai_client.GenerativeModel("gemini-2.5-flash")
        
        response = model.generate_content(
            prompt,
            generation_config=ai_client.types.GenerationConfig(
                response_mime_type="application/json",
                response_schema=RecommendationsAIList
            )
        )
        
        data = json.loads(response.text)
        matches_dict = {m["scholarship_id"]: m for m in data.get("matches", [])}
        
        results = []
        for s in scholarships:
            match_data = matches_dict.get(s["id"])
            if match_data:
                results.append({
                    "scholarship": s,
                    "match_score": match_data["match_score"],
                    "match_rationale": match_data["match_rationale"],
                    "action_steps": match_data["action_steps"]
                })
            else:
                # Fallback if specific ID was missed by LLM
                fallback = get_single_mock_match(user_profile, s)
                results.append(fallback)
                
        # Sort by match score descending
        results.sort(key=lambda x: x["match_score"], reverse=True)
        return results

    except Exception as e:
        logger.error(f"Gemini API error during recommendation: {e}. Falling back to mock engine.")
        return get_mock_recommendations(user_profile, scholarships)


# --- Graceful Fallbacks (Mock Services) ---

def get_mock_parsed_scholarship(raw_text: str, source_url: Optional[str] = None) -> ScholarshipBase:
    """Helper to mock parse scholarship info using regex/heuristics when AI key is missing."""
    logger.info("Executing mock unstructured parser fallback.")
    text_lower = raw_text.lower()
    
    # Try to extract some parameters heuristically
    title = "Extracted Scholarship Entry"
    for line in raw_text.split("\n"):
        line = line.strip()
        if len(line) > 5 and ("scholarship" in line.lower() or "fellowship" in line.lower() or "grant" in line.lower()) and len(line) < 100:
            title = line
            break
            
    provider = "Public Sponsor"
    if "foundation" in text_lower:
        provider = "Private Foundation"
    elif "university" in text_lower:
        provider = "Academic Institution"

    amount = "$2,500"
    amount_value = 2500.0
    if "$10,000" in raw_text or "10000" in raw_text:
        amount = "$10,000"
        amount_value = 10000.0
    elif "$5,000" in raw_text or "5000" in raw_text:
        amount = "$5,000"
        amount_value = 5000.0
        
    deadline = date(2026, 12, 15)
    
    education_level = "Undergraduate"
    if "high school" in text_lower or "senior" in text_lower:
        education_level = "High School"
    elif "graduate" in text_lower or "phd" in text_lower or "master" in text_lower:
        education_level = "Graduate"
        
    category = "Merit-based"
    if "stem" in text_lower or "science" in text_lower or "engineering" in text_lower:
        category = "STEM"
    elif "need" in text_lower or "income" in text_lower or "financial" in text_lower:
        category = "Need-based"
    elif "minority" in text_lower or "underrepresented" in text_lower:
        category = "Minority"

    min_gpa = 3.0
    if "gpa of 3.5" in text_lower or "3.5 gpa" in text_lower:
        min_gpa = 3.5
    elif "gpa of 2.5" in text_lower or "2.5 gpa" in text_lower:
        min_gpa = 2.5

    return ScholarshipBase(
        title=title,
        provider=provider,
        amount=amount,
        amount_value=amount_value,
        deadline=deadline,
        location="National",
        education_level=education_level,
        category=category,
        min_gpa=min_gpa,
        max_income=None,
        description="Auto-extracted scholarship from provided text. Review details and apply.",
        eligibility_criteria=f"- Must meet educational requirement: {education_level}\n- Minimum GPA: {min_gpa}",
        application_steps="1. Review source details.\n2. Complete sponsor application forms.\n3. Submit required documentation.",
        required_documents="Transcripts, Application Form",
        source_url=source_url,
        ai_summary="[Mock AI] Structured data extracted from unstructured webpage content. Review and configure your GEMINI_API_KEY to unlock advanced parsing."
    )


def get_single_mock_match(user_profile: Dict[str, Any], s: Dict[str, Any]) -> Dict[str, Any]:
    """Generates a single rule-based match score and comments."""
    score = 80
    reasons = []
    actions = []
    
    # 1. GPA check
    profile_gpa = float(user_profile.get("gpa") or 0.0)
    min_gpa = s.get("min_gpa")
    if min_gpa is not None:
        if profile_gpa < min_gpa:
            score -= 30
            reasons.append(f"Your GPA ({profile_gpa}) is below the required minimum of {min_gpa}.")
        else:
            score += 5
            reasons.append(f"Your GPA ({profile_gpa}) exceeds the requirement of {min_gpa}.")
    
    # 2. Education level check
    p_level = user_profile.get("education_level", "").lower()
    s_level = s.get("education_level", "").lower()
    if p_level and s_level and p_level != s_level:
        score -= 20
        reasons.append(f"This is for {s.get('education_level')} students, but you are listed as {user_profile.get('education_level')}.")
    else:
        reasons.append(f"Matches your educational level ({s.get('education_level')}).")

    # 3. Location check
    p_state = user_profile.get("state", "").lower()
    s_loc = s.get("location", "").lower()
    if s_loc != "national" and p_state != s_loc:
        score -= 25
        reasons.append(f"Restricted to residents of {s.get('location')}. You reside in {user_profile.get('state')}.")
    elif s_loc != "national" and p_state == s_loc:
        score += 15
        reasons.append(f"Exclusive match! You are a resident of the target state ({s.get('location')}).")

    # 4. Income check
    p_income = user_profile.get("income")
    s_max_income = s.get("max_income")
    if s_max_income is not None and p_income is not None:
        if float(p_income) > float(s_max_income):
            score -= 30
            reasons.append(f"Your income (${p_income:,}) exceeds the limit of ${s_max_income:,}.")
        else:
            score += 10
            reasons.append(f"Your household income qualifies under the need ceiling of ${s_max_income:,}.")

    # Cap score
    score = max(0, min(100, score))
    
    # Generate mock action steps
    actions.append(f"Prepare your academic transcripts (current GPA: {profile_gpa}).")
    if s.get("required_documents"):
        docs = [d.strip() for d in s["required_documents"].split(",") if d.strip()]
        for d in docs[:2]:
            actions.append(f"Gather your {d}.")
    else:
        actions.append("Draft your statement of purpose and clean your academic resume.")
        
    actions.append(f"Submit your application before the deadline on {s.get('deadline') or 'TBD'}.")

    rationale = "[Mock AI Matcher] " + " ".join(reasons)
    if not settings.GEMINI_API_KEY:
        rationale += " (Note: Configure GEMINI_API_KEY to unlock personalized LLM explanations)."

    return {
        "scholarship": s,
        "match_score": score,
        "match_rationale": rationale,
        "action_steps": actions
    }


def get_mock_recommendations(user_profile: Dict[str, Any], scholarships: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Generates rule-based recommendations when the Gemini API client is not configured."""
    logger.info("Executing mock recommendation service fallback.")
    results = []
    for s in scholarships:
        match = get_single_mock_match(user_profile, s)
        results.append(match)
        
    # Sort by match score descending
    results.sort(key=lambda x: x["match_score"], reverse=True)
    return results
