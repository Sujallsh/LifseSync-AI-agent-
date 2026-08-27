import os 
from google import genai 

# Load values from a .env file when python-dotenv is installed. Environment
# variables still work without the optional dependency.
try:
    importlib.import_module("dotenv").load_dotenv()
except ImportError:
    pass

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY is not set in the environment variables.")

#Initialize the Gemini client with the API key

client = genai.Client(api_key=GEMINI_API_KEY)

def generatte_ai_response(prompt:str) -> str:
    """queries Google gemini model and returns the response"""
    response = client.model.generate_content(
        model="gemini-2.5-flash",
        contents=prompt
    )
    return response.text    