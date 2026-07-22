# AI Scholarship Finder

An AI-powered web application that aggregates unstructured public web data about scholarships, clean-structures it into a relational database, and leverages Large Language Models (Gemini) to perform personalized student matchmaking, qualification rationalization, action task generation, and analytics.

---

## Folder Structure

```
ai-scholarship-finder/
├── backend/
│   ├── app/
│   │   ├── __init__.py          # Marks folder as Python package
│   │   ├── main.py              # Main FastAPI application router & lifespan hooks
│   │   ├── config.py            # Pydantic Settings loaders for environment configs
│   │   ├── database.py          # SQLAlchemy SQLite connection setup & session makers
│   │   ├── models.py            # Relational database models (Scholarship, UserProfile)
│   │   ├── schemas.py           # Pydantic validation schemas (requests & responses)
│   │   ├── ai_service.py        # Gemini SDK interfaces and mock engine fallbacks
│   │   └── ingest.py            # Web scraping simulation & database seeder
│   ├── .env                     # Local environment variables configuration file
│   ├── .env.example             # Template for required environment configurations
│   └── requirements.txt         # Core backend python package requirements list
├── frontend/
│   ├── index.html               # Single Page Application HTML shell
│   ├── styles.css               # Vanilla CSS rules (Frosted Glassmorphism, animations)
│   └── app.js                   # Client-side state manager, API caller & Chart.js grapher
├── data/
│   └── sample_scholarships.json # JSON array database bootstrap dataset
├── README.md                    # Complete operational manual, schemas & documentation
└── run.py                       # Root execution entrypoint script
```

---

## File Explanations

1. **`run.py`**: The root launcher. Appends the folder path to python resolver and starts the FastAPI server on port 8000 via Uvicorn.
2. **`backend/requirements.txt`**: Declares backend libraries (FastAPI for servers, SQLAlchemy for DB, Uvicorn, Pydantic, and `google-generativeai` for Gemini).
3. **`backend/.env` & `.env.example`**: Configures port, host, debug flag, local sqlite file path, and `GEMINI_API_KEY`.
4. **`backend/app/config.py`**: Uses Pydantic-Settings to load `.env` variables safely into memory with automatic type parsing.
5. **`backend/app/database.py`**: Initializes SQLAlchemy engine (with threading flags for SQLite concurrency) and exposes the database session generator (`get_db`).
6. **`backend/app/models.py`**: Declares the SQL tables `scholarships` (storing funding bounds, deadlines, and requirements) and `user_profiles` (for user settings).
7. **`backend/app/schemas.py`**: Declares Pydantic structures ensuring inputs and API responses match expected formats (validation layers).
8. **`backend/app/ai_service.py`**: Connects to the Gemini SDK. Uses Pydantic structure constraints to parse unstructured text into clean database entries. Evaluates candidate scholarships against student profiles to build scores and checklist tasks. Implements a rule-based mock engine if the API key is not set.
9. **`backend/app/ingest.py`**: Seeds the database from JSON data. Implements an HTML scraper that fetches target webpages, strips styles/scripts/tags, and passes raw text to Gemini.
10. **`backend/app/main.py`**: Combines routers, enables CORS, hooks table creation/seeding on boot, exposes REST endpoints, and mounts the SPA frontend onto the root URL (`/`).
11. **`data/sample_scholarships.json`**: Pre-written dataset featuring 8 distinct scholarships (STEM, Need-based, merit, local, etc.) to seed the app.
12. **`frontend/index.html`**: Structure for the user interface, incorporating sidebar navigation tabs, charts, lists, and dynamic modal dialogs.
13. **`frontend/styles.css`**: Styling sheets. Creates a modern dark dashboard theme with neon accent borders, glows, card pop animations, and custom scrollbars.
14. **`frontend/app.js`**: Drives the browser logic. Controls tab switches, updates Chart.js graphs, makes AJAX calls to backend APIs, updates local state, and manages checklist interactivity.

---

## Database Schema (SQLite)

### 1. Table: `scholarships`
Stores aggregate scholarship listings.

| Column Name | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | INTEGER | PRIMARY KEY, AUTOINCREMENT | Unique record ID |
| `title` | VARCHAR(255) | NOT NULL | Name of the scholarship |
| `provider` | VARCHAR(255) | NOT NULL | Hosting organization name |
| `amount` | VARCHAR(100) | NOT NULL | Human-readable value (e.g. "$10,000 / Year") |
| `amount_value` | FLOAT | DEFAULT 0.0 | Float representation for sort/queries (e.g. 10000.0) |
| `deadline` | DATE | NULLABLE | Closing date of application |
| `location` | VARCHAR(100) | DEFAULT 'National' | State restriction (e.g., 'Texas') or 'National' |
| `education_level`| VARCHAR(100) | NOT NULL | High School, Undergraduate, or Graduate |
| `category` | VARCHAR(100) | NOT NULL | Major classification: STEM, Need-based, Merit, Minority |
| `min_gpa` | FLOAT | NULLABLE | Qualifying GPA floor (e.g. 3.2) |
| `max_income` | FLOAT | NULLABLE | Qualifying family income ceiling (e.g. 50000.0) |
| `description` | TEXT | NULLABLE | Narrative summary of award purpose |
| `eligibility_criteria`| TEXT | NULLABLE | Raw/bulleted text specifying qualification criteria |
| `application_steps`| TEXT | NULLABLE | Bulleted submission guidelines |
| `required_documents`| TEXT | NULLABLE | Transcripts, essays, recommendations |
| `source_url` | VARCHAR(512) | NULLABLE | Direct URL link to apply |
| `ai_summary` | TEXT | NULLABLE | Gemini-generated condensed overview |
| `created_at` | DATETIME | DEFAULT utcnow() | Date added to database |

---

## API Documentation

### System Endpoints
* **`GET /api/health`**
  * **Description**: Returns system health status and checks if the Gemini API is configured.
  * **Response (JSON)**:
    ```json
    {
      "status": "healthy",
      "gemini_active": true,
      "timestamp": "2026-07-22T14:44:00Z"
    }
    ```

### Scholarship REST Endpoints
* **`GET /api/scholarships`**
  * **Description**: Queries scholarships list, applying criteria filters and searches.
  * **Query Parameters**:
    * `search`: filter title, provider, description (case-insensitive string match)
    * `education_level`: `High School`, `Undergraduate`, `Graduate`
    * `category`: `STEM`, `Need-based`, `Merit-based`, `Minority`
    * `location`: State name (includes 'National' matching automatically)
    * `min_amount`: float
    * `max_income`: float (returns entries where max_income is null OR max_income >= input)
  * **Response**: List of `ScholarshipResponse` JSON objects, ordered by deadline ascending.

* **`GET /api/scholarships/{id}`**
  * **Description**: Retrieve detailed scholarship object.
  * **Response**: Single `ScholarshipResponse` JSON. Returns 404 if not found.

* **`POST /api/scholarships`**
  * **Description**: Manually create an entry in the database.
  * **Request Body**: `ScholarshipCreate` JSON schema.
  * **Response**: `ScholarshipResponse` including database-assigned ID.

* **`DELETE /api/scholarships/{id}`**
  * **Description**: Delete target scholarship.
  * **Response**: HTTP 204 No Content.

### AI Service Endpoints
* **`POST /api/scholarships/ingest-text`**
  * **Description**: Parses unstructured webpage text (or URL to scrape) into database fields using Gemini.
  * **Query Parameters**: `save` (boolean, default `true` to insert into DB instantly)
  * **Request Body**:
    ```json
    {
      "raw_text": "Paste your messy copied web table or article text here...",
      "source_url": "https://example.com/scholarship-details"
    }
    ```
  * **Response**: `IngestTextResponse` schema with parsed values.

* **`POST /api/recommendations`**
  * **Description**: Evaluates scholarship candidate list against user profile using Gemini.
  * **Request Body**:
    ```json
    {
      "name": "Jane Doe",
      "education_level": "Undergraduate",
      "gpa": 3.8,
      "field_of_study": "Computer Science",
      "income": 45000,
      "state": "California",
      "interests": "STEM, leadership"
    }
    ```
  * **Response**: Returns a ranked list of qualifying scholarships. Each matches standard `ScholarshipResponse` appended with:
    * `match_score`: integer (0-100)
    * `match_rationale`: AI explanation text
    * `action_steps`: array of string tasks (e.g. ["Request CS recommendation letter", "Draft research essay"])

### Analytics Endpoints
* **`GET /api/analytics`**
  * **Description**: Returns pre-calculated totals and distributions for frontend charts.
  * **Response**:
    ```json
    {
      "total_count": 8,
      "total_funding": 80000.0,
      "average_amount": 10000.0,
      "category_distribution": [
        { "category": "STEM", "count": 3, "total_funding": 39000.0 }
      ],
      "education_distribution": [
        { "level": "Undergraduate", "count": 6 }
      ],
      "upcoming_deadlines": [
        { "id": 1, "title": "National STEM Excellence", "deadline": "2026-10-15", "days_remaining": 85 }
      ]
    }
    ```

---

## Installation & Setup Guide

### Prerequisites
- Python 3.9, 3.10, or 3.11 installed.

### 1. Clone the project and Navigate to Folder
Create and navigate into the workspace directory:
```bash
cd ai-scholarship-finder
```

### 2. Configure Environment variables
Rename `backend/.env.example` to `backend/.env`:
```bash
cp backend/.env.example backend/.env
```
Open `backend/.env` in a text editor. If you want full AI support, supply your Gemini API key:
```env
GEMINI_API_KEY=AIzaSyYourActualKeyFromGoogleAIStudio
```
*(Note: If left empty, the application runs smoothly using local rule-based parsing and matchmaking fallbacks).*

### 3. Install Dependencies
It is recommended to run in a Python virtual environment:
```bash
# Create virtual environment
python -m venv venv

# Activate on Windows Powershell:
.\venv\Scripts\Activate.ps1
# Or Windows CMD:
.\venv\Scripts\activate.bat
# Or macOS/Linux:
source venv/bin/activate

# Install requirements
pip install -r backend/requirements.txt
```

### 4. Run the Dev Server
Launch the server via root `run.py`:
```bash
python run.py
```
This initializes the SQLite database file `scholarships.db` in the workspace root, seeds 8 mock scholarships automatically, and boots Uvicorn.

- **Frontend User Interface**: [http://127.0.0.1:8000/](http://127.0.0.1:8000/)
- **Swagger Interactive API documentation**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

---

## Deployment Steps

### GitHub Repository Setup
1. Initialize git, create `.gitignore`, add files, and commit:
   ```bash
   git init
   git add .
   git commit -m "Initial commit of AI Scholarship Finder"
   ```
2. Create a new repository on GitHub (e.g. `ai-scholarship-finder`).
3. Connect local repo and push:
   ```bash
   git remote add origin https://github.com/YOUR_USERNAME/ai-scholarship-finder.git
   git branch -M main
   git push -u origin main
   ```

### Render Deployment (FastAPI Backend + Frontend)
Render is an excellent platform for deploying FastAPI applications.

1. **Log in to Render** ([https://render.com](https://render.com)) and click **New > Web Service**.
2. **Link your GitHub Repository**: Select your `ai-scholarship-finder` repository.
3. **Configure Web Service details**:
   - **Name**: `ai-scholarship-finder`
   - **Runtime**: `Python`
   - **Build Command**: `pip install -r backend/requirements.txt`
   - **Start Command**: `python run.py` (Wait, Render sets environment variables differently. To run production grade, you might want to use `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT` as the start command, or ensure `run.py` handles reading the `$PORT` environment variable. Our `run.py` uses `settings.PORT` which is loaded from `PORT` in `.env` or system environment. So `python run.py` works if `PORT` is passed by Render!)
4. **Environment Variables**:
   Click on the **Environment** tab on Render and add the following keys:
   - `GEMINI_API_KEY` = `[Your Google AI Studio Gemini API Key]`
   - `PORT` = `10000` (Render binds the app automatically to this port)
   - `HOST` = `0.0.0.0` (Allows external requests)
   - `DEBUG` = `False`
   - `DATABASE_URL` = `sqlite:///./scholarships.db` (Or, if you deploy a PostgreSQL DB on Render, you can supply your PostgreSQL connection URI like `postgresql://user:pass@host:port/dbname` here! FastAPI's SQLAlchemy setup will connect automatically).
5. Click **Deploy Web Service**. Render will install dependencies and start the app. The URL provided by Render will serve the web interface.
