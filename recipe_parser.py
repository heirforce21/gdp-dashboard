"""Recipe parsing and grocery list generation using Claude API."""

import json
import base64
import re
import anthropic
import requests
from bs4 import BeautifulSoup

EXTRACT_PROMPT = """You are a recipe ingredient extractor. Given a recipe (as text or an image), extract:

1. The recipe name
2. The number of servings (if mentioned)
3. All ingredients with their quantities and units

Return ONLY valid JSON in this exact format (no markdown fencing):
{
  "recipe_name": "Name of the dish",
  "servings": "4 servings",
  "ingredients": [
    {
      "name": "chicken breast",
      "quantity": "2",
      "unit": "lbs",
      "category": "Meat & Seafood",
      "original_text": "2 lbs chicken breast, boneless skinless"
    }
  ]
}

Categories must be one of:
- Produce
- Meat & Seafood
- Dairy & Eggs
- Bakery & Bread
- Frozen
- Canned & Jarred
- Grains, Pasta & Rice
- Spices & Seasonings
- Oils & Condiments
- Baking
- Beverages
- Snacks
- Other

Rules:
- Combine duplicate ingredients (e.g. if butter appears twice, sum quantities)
- Normalize ingredient names to their grocery-store form (e.g. "garlic cloves" -> "garlic")
- Keep the original_text as it appeared in the recipe
- If quantity is vague (e.g. "a pinch"), keep it as-is
- If no servings are mentioned, set servings to "Not specified"
"""


def fetch_recipe_from_url(url: str) -> str:
    """Fetch and extract readable text from a recipe URL."""
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        )
    }
    response = requests.get(url, headers=headers, timeout=15)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    # Remove script and style elements
    for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
        tag.decompose()

    # Try to find structured recipe data (JSON-LD)
    json_ld_scripts = soup.find_all("script", type="application/ld+json")
    for script in json_ld_scripts:
        try:
            data = json.loads(script.string)
            recipe_text = _extract_from_json_ld(data)
            if recipe_text:
                return recipe_text
        except (json.JSONDecodeError, TypeError):
            continue

    # Fall back to extracting the main content text
    # Look for common recipe containers
    main_content = (
        soup.find("article")
        or soup.find(class_=re.compile(r"recipe", re.I))
        or soup.find("main")
        or soup.find("body")
    )

    if main_content:
        text = main_content.get_text(separator="\n", strip=True)
    else:
        text = soup.get_text(separator="\n", strip=True)

    # Trim to a reasonable length for the API
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    return "\n".join(lines[:300])


def _extract_from_json_ld(data) -> str | None:
    """Extract recipe info from JSON-LD structured data."""
    if isinstance(data, list):
        for item in data:
            result = _extract_from_json_ld(item)
            if result:
                return result
        return None

    if isinstance(data, dict):
        # Check if this is a recipe directly
        schema_type = data.get("@type", "")
        if isinstance(schema_type, list):
            schema_type = " ".join(schema_type)

        if "Recipe" in schema_type:
            return _format_json_ld_recipe(data)

        # Check @graph
        if "@graph" in data:
            return _extract_from_json_ld(data["@graph"])

    return None


def _format_json_ld_recipe(data: dict) -> str:
    """Format a JSON-LD recipe object into readable text."""
    parts = []
    if name := data.get("name"):
        parts.append(f"Recipe: {name}")
    if servings := data.get("recipeYield"):
        if isinstance(servings, list):
            servings = servings[0]
        parts.append(f"Servings: {servings}")
    if ingredients := data.get("recipeIngredient"):
        parts.append("\nIngredients:")
        for ing in ingredients:
            parts.append(f"- {ing}")
    if instructions := data.get("recipeInstructions"):
        parts.append("\nInstructions:")
        if isinstance(instructions, list):
            for i, step in enumerate(instructions, 1):
                if isinstance(step, dict):
                    step = step.get("text", str(step))
                parts.append(f"{i}. {step}")
        else:
            parts.append(str(instructions))
    return "\n".join(parts)


def extract_ingredients_from_image(
    image_bytes: bytes, media_type: str, api_key: str
) -> dict:
    """Send a recipe image to Claude and extract ingredients."""
    client = anthropic.Anthropic(api_key=api_key)
    image_b64 = base64.standard_b64encode(image_bytes).decode("utf-8")

    message = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=2048,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": media_type,
                            "data": image_b64,
                        },
                    },
                    {
                        "type": "text",
                        "text": EXTRACT_PROMPT
                        + "\n\nExtract the ingredients from this recipe image.",
                    },
                ],
            }
        ],
    )
    return _parse_response(message.content[0].text)


def extract_ingredients_from_text(recipe_text: str, api_key: str) -> dict:
    """Send recipe text to Claude and extract ingredients."""
    client = anthropic.Anthropic(api_key=api_key)

    message = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=2048,
        messages=[
            {
                "role": "user",
                "content": (
                    EXTRACT_PROMPT
                    + f"\n\nExtract the ingredients from this recipe:\n\n{recipe_text}"
                ),
            }
        ],
    )
    return _parse_response(message.content[0].text)


def _parse_response(text: str) -> dict:
    """Parse the JSON response from Claude."""
    # Try direct parse first
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Try to find JSON in markdown code fence
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if match:
        return json.loads(match.group(1))

    # Try to find any JSON object in the text
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        return json.loads(match.group(0))

    raise ValueError(f"Could not parse response as JSON:\n{text[:500]}")


# Category display order and emoji mapping
CATEGORY_CONFIG = {
    "Produce": "🥬",
    "Meat & Seafood": "🥩",
    "Dairy & Eggs": "🥛",
    "Bakery & Bread": "🍞",
    "Frozen": "🧊",
    "Canned & Jarred": "🥫",
    "Grains, Pasta & Rice": "🍚",
    "Spices & Seasonings": "🧂",
    "Oils & Condiments": "🫒",
    "Baking": "🧁",
    "Beverages": "🥤",
    "Snacks": "🍿",
    "Other": "📦",
}


def group_by_category(ingredients: list[dict]) -> dict[str, list[dict]]:
    """Group ingredients by their grocery store category."""
    groups: dict[str, list[dict]] = {}
    for item in ingredients:
        cat = item.get("category", "Other")
        if cat not in CATEGORY_CONFIG:
            cat = "Other"
        groups.setdefault(cat, []).append(item)

    # Return in display order
    ordered = {}
    for cat in CATEGORY_CONFIG:
        if cat in groups:
            ordered[cat] = groups[cat]
    return ordered


def format_grocery_list_text(recipe_name: str, grouped: dict) -> str:
    """Format the grocery list as plain text for export."""
    lines = [f"Grocery List for: {recipe_name}", "=" * 40, ""]
    for category, items in grouped.items():
        emoji = CATEGORY_CONFIG.get(category, "")
        lines.append(f"{emoji} {category}")
        lines.append("-" * 30)
        for item in items:
            qty = item.get("quantity", "")
            unit = item.get("unit", "")
            name = item.get("name", "")
            qty_str = f"{qty} {unit}".strip()
            if qty_str:
                lines.append(f"  [ ] {qty_str} {name}")
            else:
                lines.append(f"  [ ] {name}")
        lines.append("")
    return "\n".join(lines)
