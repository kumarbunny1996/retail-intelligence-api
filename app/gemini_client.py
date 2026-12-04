
from google import genai


def create_gemini_client(api_key: str):
    sdk_client = genai.Client(api_key=api_key)
    return sdk_client.aio
