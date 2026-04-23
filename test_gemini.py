# Install the SDK first:
# pip install google-genai
from google import genai
import importlib
from importlib import util as importlib_util
import os

dotenv_module = importlib.import_module("dotenv") if importlib_util.find_spec("dotenv") else None
if dotenv_module and hasattr(dotenv_module, "load_dotenv"):
    dotenv_module.load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")
client = genai.Client(api_key=API_KEY)

# Generate text using Gemini
response = client.models.generate_content(
    model="gemini-2.5-flash",
    contents="Explain quantum computing in simple terms.",
)
print(response.text)