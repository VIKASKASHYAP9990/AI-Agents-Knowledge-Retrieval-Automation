import os
import sys
import uvicorn

# Append root directory to sys.path to ensure modules resolve correctly
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from backend.app.config import settings

if __name__ == "__main__":
    print(f"============================================================")
    print(f"           AI SCHOLARSHIP FINDER DEV SERVER                 ")
    print(f"============================================================")
    print(f" Host:     {settings.HOST}")
    print(f" Port:     {settings.PORT}")
    print(f" DB Url:   {settings.DATABASE_URL}")
    print(f" Debug:    {settings.DEBUG}")
    print(f" API Docs: http://{settings.HOST}:{settings.PORT}/docs")
    print(f" Frontend: http://{settings.HOST}:{settings.PORT}/")
    print(f"============================================================")
    
    uvicorn.run(
        "backend.app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG
    )
