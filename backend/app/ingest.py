import os
import json
import re
import logging
import httpx
from datetime import date
from sqlalchemy.orm import Session
from .models import Scholarship
from .schemas import ScholarshipBase
from .ai_service import parse_unstructured_text

logger = logging.getLogger("ingest")

def seed_scholarships(db: Session):
    """Seed the database with sample scholarships if it is empty."""
    # Check if we already have data
    count = db.query(Scholarship).count()
    if count > 0:
        logger.info(f"Database already contains {count} scholarships. Skipping seeding.")
        return

    # Find the JSON file
    # We navigate from backend/app/ingest.py to data/sample_scholarships.json
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
    json_path = os.path.join(base_dir, "data", "sample_scholarships.json")
    
    if not os.path.exists(json_path):
        logger.error(f"Sample dataset not found at {json_path}")
        return

    try:
        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            
        for item in data:
            # Parse date
            deadline_date = None
            if item.get("deadline"):
                try:
                    deadline_date = date.fromisoformat(item["deadline"])
                except ValueError:
                    pass
            
            db_scholarship = Scholarship(
                title=item["title"],
                provider=item["provider"],
                amount=item["amount"],
                amount_value=float(item.get("amount_value", 0.0)),
                deadline=deadline_date,
                location=item.get("location", "National"),
                education_level=item["education_level"],
                category=item["category"],
                min_gpa=item.get("min_gpa"),
                max_income=item.get("max_income"),
                description=item.get("description"),
                eligibility_criteria=item.get("eligibility_criteria"),
                application_steps=item.get("application_steps"),
                required_documents=item.get("required_documents"),
                source_url=item.get("source_url"),
                ai_summary=item.get("ai_summary")
            )
            db.add(db_scholarship)
            
        db.commit()
        logger.info(f"Successfully seeded database with {len(data)} sample scholarships.")
    except Exception as e:
        db.rollback()
        logger.error(f"Error seeding database: {e}")


async def scrape_scholarship_url(url: str) -> str:
    """Fetches a webpage and returns clean, stripped text suitable for Gemini parsing."""
    logger.info(f"Attempting to scrape url: {url}")
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    
    try:
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            response = await client.get(url, headers=headers)
            if response.status_code != 200:
                raise Exception(f"HTTP error {response.status_code} fetching page")
                
            html = response.text
            
            # Simple, robust regex-based HTML text cleaning (avoiding beautifulsoup dependency)
            # Remove scripts and style sections
            html_clean = re.sub(r'<script\b[^<]*(?:(?!<\/script>)<[^<]*)*<\/script>', '', html, flags=re.IGNORECASE)
            html_clean = re.sub(r'<style\b[^<]*(?:(?!<\/style>)<[^<]*)*<\/style>', '', html_clean, flags=re.IGNORECASE)
            
            # Remove comments
            html_clean = re.sub(r'<!--.*?-->', '', html_clean, flags=re.DOTALL)
            
            # Replace HTML tags with space
            text = re.sub(r'<[^>]+>', ' ', html_clean)
            
            # Unescape basic HTML entities
            text = html.parser.HTMLParser().unescape(text)
            
            # Collapse multiple spaces/newlines
            text = re.sub(r'\s+', ' ', text).strip()
            
            # Truncate clean text if it is excessively long (Gemini context limits / performance)
            if len(text) > 10000:
                text = text[:10000] + "... (truncated)"
                
            return text
            
    except Exception as e:
        logger.error(f"Failed to scrape url {url}: {e}")
        raise e


async def ingest_from_url(url: str) -> ScholarshipBase:
    """Combines scraping and Gemini parsing to ingest a scholarship from a URL."""
    try:
        clean_text = await scrape_scholarship_url(url)
        parsed = await parse_unstructured_text(clean_text, source_url=url)
        return parsed
    except Exception as e:
        logger.error(f"Ingestion from URL failed: {e}")
        raise e
