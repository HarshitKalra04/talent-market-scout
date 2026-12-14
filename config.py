
import os
from dotenv import load_dotenv

load_dotenv()
if os.getenv("GEMINI_API_KEY"):
    os.environ["GOOGLE_API_KEY"] = os.getenv("GEMINI_API_KEY")


def required_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value or value.startswith("your_"):
        raise RuntimeError(
            f"Missing {name}. Please check your .env file and add your credentials."
        )
    return value


GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

ADZUNA_COUNTRY = os.getenv("ADZUNA_COUNTRY", "in").lower()
DEFAULT_CURRENCY = os.getenv("DEFAULT_CURRENCY", "INR")
TARGET_POSTINGS = int(os.getenv("TARGET_POSTINGS", "30"))
RESULTS_PER_QUERY = int(os.getenv("RESULTS_PER_QUERY", "20"))
