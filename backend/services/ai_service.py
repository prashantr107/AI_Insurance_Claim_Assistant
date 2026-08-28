from google import genai
from google.genai import types
from config import settings
import json
import logging
import traceback

logger = logging.getLogger(__name__)

# Client is initialised lazily inside the function so import never fails
# even if GEMINI_API_KEY is not yet set in the environment.

# Supported image MIME types
_IMAGE_MIME_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".gif": "image/gif",
}


def analyze_claim_with_gemini(
    claim_description: str,
    claim_type: str,
    estimated_amount: float,
    image_paths: list = None
):
    """
    Analyze an insurance claim using the Gemini 1.5 Flash model.
    Optionally includes images if they were uploaded with the claim.
    Images are passed as raw bytes (inline_data Parts) — compatible with
    the google-genai v2 SDK.
    """
    prompt = f"""
You are an expert AI assistant for an insurance claims platform.
Analyze the following claim submission and provide a structured JSON response.

Claim Type: {claim_type}
Estimated Amount: ${estimated_amount:,.2f}
Description: {claim_description}

Provide ONLY a valid JSON object (no markdown, no extra text) with exactly these keys:
- "summary": A brief 1-2 sentence summary of the claim and your overall assessment.
- "category": Suggested specific claim category (e.g., "Vehicle Collision", "Water Damage", "Residential Burglary").
- "missing_information": A string describing what key information or documents are likely missing.
- "risk_score": Exactly one of: "Low", "Medium", or "High" — representing the fraud risk or complexity.
- "recommendation": A brief, actionable recommendation for the manager reviewing this claim.

JSON Output:
"""

    import os

    # Build content parts list — start with the prompt text
    content_parts: list = [prompt]

    # Attach images as inline bytes — this is the correct approach for google-genai v2+
    if image_paths:
        for path in image_paths:
            ext = os.path.splitext(path)[1].lower()
            mime_type = _IMAGE_MIME_TYPES.get(ext)
            if not mime_type:
                logger.warning(f"Skipping unsupported image type: {path}")
                continue
            if not os.path.exists(path):
                logger.warning(f"Image file not found, skipping: {path}")
                continue
            try:
                with open(path, "rb") as f:
                    image_bytes = f.read()
                content_parts.append(
                    types.Part.from_bytes(data=image_bytes, mime_type=mime_type)
                )
                logger.info(f"Attached image to Gemini request: {path} ({mime_type})")
            except Exception as e:
                logger.error(f"Failed to read image {path}: {e}")

    try:
        if not settings.GEMINI_API_KEY:
            raise ValueError("GEMINI_API_KEY is not set in the .env file.")

        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        response = client.models.generate_content(
            model="gemini-3.6-flash",
            contents=content_parts,
        )

        text = response.text.strip()

        # Strip markdown code fences if present
        if text.startswith("```json"):
            text = text[7:]
        if text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]

        parsed_data = json.loads(text.strip())

        # Normalise risk_score to one of the three accepted values
        risk = parsed_data.get("risk_score", "Medium")
        if risk not in ("Low", "Medium", "High"):
            parsed_data["risk_score"] = "Medium"

        return parsed_data

    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse Gemini JSON response: {e}")
        return {
            "summary": "AI analysis completed but response could not be parsed.",
            "category": claim_type,
            "missing_information": "Could not be determined by AI.",
            "risk_score": "Medium",
            "recommendation": "Manual review required due to AI parsing error."
        }
    except Exception as e:
        # Log the full traceback so the real cause is visible in server logs
        logger.error(f"Error calling Gemini API: {e}\n{traceback.format_exc()}")
        return {
            "summary": "AI analysis failed due to an error.",
            "category": claim_type,
            "missing_information": "Could not be determined by AI.",
            "risk_score": "Medium",
            "recommendation": f"Manual review required. AI error: {str(e)}"
        }
