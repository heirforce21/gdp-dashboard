import streamlit as st

from recipe_parser import (
    CATEGORY_CONFIG,
    extract_ingredients_from_image,
    extract_ingredients_from_text,
    fetch_recipe_from_url,
    format_grocery_list_text,
    group_by_category,
)

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Recipe Grocery List",
    page_icon=":shopping_trolley:",
    layout="wide",
)

# ---------------------------------------------------------------------------
# Custom CSS
# ---------------------------------------------------------------------------
st.markdown(
    """
<style>
    /* Tighter spacing for the grocery list */
    div[data-testid="stCheckbox"] { margin-bottom: -10px; }
    .grocery-header { font-size: 1.1rem; font-weight: 600; margin-top: 1rem; }
    .ingredient-note { color: #888; font-size: 0.85rem; }
</style>
""",
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Session state defaults
# ---------------------------------------------------------------------------
if "grocery_data" not in st.session_state:
    st.session_state.grocery_data = None
if "checked_items" not in st.session_state:
    st.session_state.checked_items = set()

# ---------------------------------------------------------------------------
# Sidebar — API key
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header(":key: API Configuration")
    api_key = st.text_input(
        "Anthropic API Key",
        type="password",
        help="Your key is only used for this session and never stored.",
    )

    st.divider()
    st.markdown(
        "### How it works\n"
        "1. Enter your Anthropic API key\n"
        "2. Upload a recipe photo **or** paste a URL\n"
        "3. Claude extracts ingredients automatically\n"
        "4. Get an organized grocery list by store aisle\n"
    )

    if st.session_state.grocery_data:
        st.divider()
        st.header(":bar_chart: List Stats")
        data = st.session_state.grocery_data
        total = len(data.get("ingredients", []))
        checked = len(st.session_state.checked_items)
        st.metric("Total items", total)
        st.metric("Checked off", checked)
        if total > 0:
            st.progress(checked / total)

# ---------------------------------------------------------------------------
# Main page
# ---------------------------------------------------------------------------
st.title(":shopping_trolley: Recipe Grocery List")
st.markdown("Turn any recipe into an organized grocery list — snap a photo or paste a link.")

tab_photo, tab_url = st.tabs([":camera: Recipe Photo", ":link: Recipe URL"])

# ---------------------------------------------------------------------------
# Tab 1 — Photo upload
# ---------------------------------------------------------------------------
with tab_photo:
    uploaded_file = st.file_uploader(
        "Upload a recipe image",
        type=["jpg", "jpeg", "png", "webp", "gif"],
        help="Take a photo of a recipe card, cookbook page, or screenshot.",
    )

    if uploaded_file:
        col_img, col_spacer = st.columns([1, 1])
        with col_img:
            st.image(uploaded_file, caption="Uploaded recipe", use_container_width=True)

    if st.button("Extract Ingredients from Photo", type="primary", key="btn_photo", disabled=not uploaded_file):
        if not api_key:
            st.error("Please enter your Anthropic API key in the sidebar.")
        else:
            with st.spinner("Analyzing recipe image with Claude..."):
                try:
                    image_bytes = uploaded_file.getvalue()
                    # Map upload type to media type
                    ext = uploaded_file.name.rsplit(".", 1)[-1].lower()
                    media_map = {
                        "jpg": "image/jpeg",
                        "jpeg": "image/jpeg",
                        "png": "image/png",
                        "webp": "image/webp",
                        "gif": "image/gif",
                    }
                    media_type = media_map.get(ext, "image/jpeg")

                    result = extract_ingredients_from_image(image_bytes, media_type, api_key)
                    st.session_state.grocery_data = result
                    st.session_state.checked_items = set()
                    st.rerun()
                except Exception as e:
                    st.error(f"Failed to extract ingredients: {e}")

# ---------------------------------------------------------------------------
# Tab 2 — URL input
# ---------------------------------------------------------------------------
with tab_url:
    recipe_url = st.text_input(
        "Paste a recipe URL",
        placeholder="https://www.allrecipes.com/recipe/...",
    )

    if st.button("Extract Ingredients from URL", type="primary", key="btn_url", disabled=not recipe_url):
        if not api_key:
            st.error("Please enter your Anthropic API key in the sidebar.")
        else:
            with st.spinner("Fetching recipe page..."):
                try:
                    recipe_text = fetch_recipe_from_url(recipe_url)
                except Exception as e:
                    st.error(f"Could not fetch the URL: {e}")
                    st.stop()

            with st.spinner("Extracting ingredients with Claude..."):
                try:
                    result = extract_ingredients_from_text(recipe_text, api_key)
                    st.session_state.grocery_data = result
                    st.session_state.checked_items = set()
                    st.rerun()
                except Exception as e:
                    st.error(f"Failed to extract ingredients: {e}")

# ---------------------------------------------------------------------------
# Grocery list display
# ---------------------------------------------------------------------------
if st.session_state.grocery_data:
    data = st.session_state.grocery_data
    recipe_name = data.get("recipe_name", "Unknown Recipe")
    servings = data.get("servings", "Not specified")
    ingredients = data.get("ingredients", [])

    st.divider()

    # Recipe header
    col_title, col_servings, col_actions = st.columns([3, 1, 2])
    with col_title:
        st.header(f":fork_and_knife: {recipe_name}")
    with col_servings:
        st.metric("Servings", servings)
    with col_actions:
        grouped = group_by_category(ingredients)
        grocery_text = format_grocery_list_text(recipe_name, grouped)
        st.download_button(
            ":arrow_down: Download List",
            data=grocery_text,
            file_name="grocery_list.txt",
            mime="text/plain",
        )
        if st.button(":wastebasket: Clear List"):
            st.session_state.grocery_data = None
            st.session_state.checked_items = set()
            st.rerun()

    st.caption(f"{len(ingredients)} ingredients across {len(grouped)} categories")

    # Render grocery categories in columns
    col_left, col_right = st.columns(2)
    category_list = list(grouped.items())

    for idx, (category, items) in enumerate(category_list):
        target_col = col_left if idx % 2 == 0 else col_right
        emoji = CATEGORY_CONFIG.get(category, "")

        with target_col:
            st.markdown(f"### {emoji} {category}")
            for item in items:
                qty = item.get("quantity", "")
                unit = item.get("unit", "")
                name = item.get("name", "")
                original = item.get("original_text", "")

                qty_str = f"**{qty} {unit}** ".strip() + " " if qty else ""
                item_key = f"{category}:{name}"

                checked = st.checkbox(
                    f"{qty_str}{name}",
                    key=item_key,
                    value=item_key in st.session_state.checked_items,
                    help=f"Recipe says: {original}" if original else None,
                )
                if checked:
                    st.session_state.checked_items.add(item_key)
                else:
                    st.session_state.checked_items.discard(item_key)

else:
    # Empty state
    st.markdown("---")
    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown("### :camera: Snap a Photo")
        st.markdown("Take a picture of a recipe from a cookbook, magazine, or handwritten card.")
    with col2:
        st.markdown("### :link: Paste a Link")
        st.markdown("Share a URL from any recipe website and we'll extract the ingredients.")
    with col3:
        st.markdown("### :memo: Get Your List")
        st.markdown("Ingredients are automatically sorted by grocery store aisle for easy shopping.")
