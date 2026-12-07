from pathlib import Path
from fastapi.staticfiles import StaticFiles
from app.main import app

web = Path(__file__).resolve().parent / "web"

app.mount(
    "/",
    StaticFiles(directory=str(web), html=True),
    name="frontend",
)
