import google.generativeai as genai
from backend.config import settings
import json
import logging
from PIL import Image
import os

logger = logging.getLogger(__name__)

# Configure Gemini API
genai.configure(api_key=settings.GEMINI_API_KEY)
model = genai.GenerativeModel('gemini-1.5-flash')

def analyze_claim_with_gemini(claim_description: str, claim_type: str, estimated_amount: float, image_paths: list = None):
    prompt = f"""
    You are an AI assistant for an insurance claims platform. 
    Analyze the following claim submission and any provided images of the damage, then provide a structured JSON response.
    
    Claim Type: {claim_type}
    Estimated Amount: {estimated_amount}
    Description: {claim_description}
    
    If images are provided, assess the visible damage in the images. Verify if the damage aligns with the description and the estimated repair amount.
    
    Provide the output strictly as a JSON object with the following keys:
    - "summary": A brief 1-2 sentence summary of the claim and your assessment of the visual damage.
    - "category": Suggested specific claim category (e.g., "Vehicle Collision", "Water Damage").
    - "missing_information": What information or documents are likely missing based on the description and images.
    - "risk_score": A string value: "Low", "Medium", or "High" representing the potential fraud risk or complexity.
    - "recommendation": Advice for the manager based on your analysis of the text and images.
    
    JSON Output:
    """
    
    contents = [prompt]
    if image_paths:
        for path in image_paths:
            if os.path.exists(path):
                try:
                    img = Image.open(path)
                    contents.append(img)
                except Exception as e:
                    logger.error(f"Failed to load image {path}: {e}")
                    
    try:
        response = model.generate_content(contents)
        # Extract JSON from potential markdown blocks
        text = response.text
        if text.startswith("```json"):
            text = text[7:]
        if text.endswith("```"):
            text = text[:-3]
        if text.startswith("```"):
             text = text[3:]
        
        parsed_data = json.loads(text.strip())
        return parsed_data
    except Exception as e:
        logger.error(f"Error calling Gemini API: {e}")
        return {
            "summary": "AI analysis failed due to an error.",
            "category": claim_type,
            "missing_information": "Could not be determined by AI.",
            "risk_score": "Medium",
            "recommendation": "Manual review required. AI analysis failed."
        }
