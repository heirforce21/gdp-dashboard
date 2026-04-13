# :shopping_cart: Recipe Grocery List

Turn any recipe into an organized grocery list. Snap a photo of a recipe or paste a link, and the app automatically extracts ingredients and sorts them by grocery store aisle.

## Features

- **Photo upload** — Take a picture of a recipe card, cookbook page, or screenshot and upload it
- **URL import** — Paste a link from any recipe website (supports JSON-LD structured data for better accuracy)
- **Smart extraction** — Uses Claude to intelligently parse ingredients, quantities, and units
- **Aisle-organized list** — Ingredients are categorized into grocery store sections (Produce, Dairy, Meat, Pantry, etc.)
- **Interactive checklist** — Check off items as you shop
- **Export** — Download your grocery list as a text file

## How to run it

1. Install the requirements

   ```
   pip install -r requirements.txt
   ```

2. Run the app

   ```
   streamlit run streamlit_app.py
   ```

3. Enter your [Anthropic API key](https://console.anthropic.com/) in the sidebar

4. Upload a recipe photo or paste a recipe URL, and get your grocery list!

## Tech stack

- **[Streamlit](https://streamlit.io/)** — UI framework
- **[Claude API](https://docs.anthropic.com/)** — Recipe understanding and ingredient extraction (via vision and text)
- **[BeautifulSoup](https://www.crummy.com/software/BeautifulSoup/)** — Recipe webpage scraping with JSON-LD support
