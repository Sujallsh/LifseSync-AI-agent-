import os
import httpx
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
from pydantic import ValidationError

from app.schemas import PlanResponse

load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL") or "gemini-3.6-flash"

client = (
    genai.Client(api_key=GEMINI_API_KEY, http_options=types.HttpOptions(timeout=30_000))
    if GEMINI_API_KEY
    else None
)


class AIServiceError(RuntimeError):
    """Gemini is unavailable or did not return usable content."""


def _generate_text(prompt: str, config: types.GenerateContentConfig | None = None) -> str:
    if client is None:
        raise AIServiceError("Gemini is not configured.")

    try:
        response = client.models.generate_content(model=GEMINI_MODEL, contents=prompt, config=config)
    except (errors.APIError, httpx.HTTPError) as error:
        raise AIServiceError("Gemini request failed.") from error

    if not response.text or not response.text.strip():
        raise AIServiceError("Gemini returned an empty response.")
    return response.text


def generate_ai_response(prompt: str) -> str:
    return _generate_text(prompt)


PLANNING_INSTRUCTIONS = """
You are LifeSync, a practical life-planning assistant.

Your task is to help a user create an actionable plan for their goal.

Decide whether essential information is missing:
- If it is missing, set needs_clarification to true.
- Ask one short, focused question in question.
- Set title and total_minutes to null and leave all lists empty.

If you have enough information:
- Set needs_clarification to false.
- Set question to null.
- Create a realistic plan.
- Include clear steps in the correct order.
- Use realistic duration estimates in minutes.
- State reasonable assumptions instead of silently inventing facts.
- Include materials or groceries in shopping_list when relevant.
- For food plans, include a useful safety tip.

Return data that follows the provided schema exactly.
"""


def generate_plan(goal: str) -> PlanResponse:
    response = _generate_text(
        goal,
        config=types.GenerateContentConfig(
            system_instruction=PLANNING_INSTRUCTIONS,
            response_mime_type="application/json",
            response_json_schema=PlanResponse.model_json_schema(),
        ),
    )
    try:
        return PlanResponse.model_validate_json(response)
    except ValidationError as error:
        raise AIServiceError("Gemini returned an invalid plan.") from error
