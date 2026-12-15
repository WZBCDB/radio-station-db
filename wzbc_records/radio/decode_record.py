"""
decode_record.py
Processes a folder of record images using:

Google Gemini Flash → reads label text, condition, comments from photo
Discogs API → metadata (release date, genre, etc.)
pandas + openpyxl → writes results to Excel

Setup:

Install Miniconda (if you don't have conda already):
Download from: https://www.anaconda.com/download/success
Run the installer, then restart your terminal.
Verify with: conda --version

Create and activate a dedicated conda environment (keeps your work env untouched):
conda create -n radio python=3.11 -y
conda activate radio

Install dependencies:
pip install google-genai requests pandas openpyxl Pillow

To deactivate when done:
conda deactivate

API Keys:
GEMINI_API_KEY → https://aistudio.google.com
DISCOGS_TOKEN → discogs.com > Settings > Developers > Generate Token
"""

import os
import json
import time
import requests
import pandas as pd
import concurrent.futures
from google import genai
from google.genai import types
from PIL import Image
from pathlib import Path
import re

# ---------------------------------------------------------------------------
# CONFIGURATION — fill these in or set as environment variables
# ---------------------------------------------------------------------------
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
DISCOGS_TOKEN = os.getenv("DISCOGS_TOKEN", "")

IMAGE_FOLDER = str(Path(__file__).resolve().parent / "records")
OUTPUT_EXCEL = str(Path(__file__).resolve().parent / "records.xlsx")
RERUN_EXISTING_ONCE = os.getenv("RERUN_EXISTING_ONCE", "0").strip().lower() in {"1", "true", "yes"}

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff"}
OUTPUT_COLUMNS = ["Filename", "Artist", "Album", "Release Date", "Genre", "Condition", "Comments"]


def normalize_filename_for_match(name: str | None) -> str | None:
    """Normalize filename for stable skip/de-dup checks across runs."""
    if name is None:
        return None
    normalized = Path(str(name).strip()).name.lower()
    return normalized or None

def extract_filename_number(filename: str) -> int | None:
    """Extract the first sequence of digits from the filename."""
    match = re.search(r'\d+', filename)
    return int(match.group()) if match else None

# Discogs rate limit: 60 requests/min for authenticated users
DISCOGS_DELAY_SECONDS = 1.1

# Gemini rate limit: ~15 requests/min for free tier
GEMINI_DELAY_SECONDS = 4.0  # ~15 requests/min

# Genre-to-symbol mapping
GENRE_SYMBOLS = {
    # Core Genres
    "Jazz": "-Z",
    "Country": "-4",
    "Blues": "-5",
    "Rock": "-6",
    "Pop": "-P",
    "Metal": "-M",
    "Hip Hop": "-U",
    "Reggae": "-R",
    "Electronic": "-EL",
    "Folk": "-F",
    "World": "-I",
    # Subgenres and Related Categories
    "Funk": "-FK",
    "Soul": "-SO",
    "Latin": "-P",  # Grouped with Pop
    # Classical and Easy Listening
    "Classical": "-EZ",
    "Easy Listening": "-EZ",
    "Stage & Screen": "-EZ",
    "Soundtrack": "-EZ",
    "Children's": "-EZ",
    # Miscellaneous
    "NCP": "-X",
    "Non-Music": "-X",
    "Experimental": "-X",
    "Ambient": "-X",  # Grouped with NCP
    "Various Artists": "-VA",
}

GENRE_ALIASES = {
    "folk, world, & country": ["Folk", "World", "Country"],
    "folk world & country": ["Folk", "World", "Country"],
    "hip-hop": ["Hip Hop"],
    "hip hop": ["Hip Hop"],
}


def map_genres_to_symbols(genres: list[str] | None) -> str | None:
    """Map Discogs genres to internal tag symbols, including combined labels."""
    if not genres:
        return None

    tags: list[str] = []
    seen: set[str] = set()

    def add_tag(symbol: str):
        # Enforce exactly one leading dash per tag (e.g., -F, -I, -4).
        normalized_symbol = f"-{str(symbol).lstrip('-').strip()}" if symbol else ""
        if normalized_symbol and normalized_symbol not in seen:
            seen.add(normalized_symbol)
            tags.append(normalized_symbol)

    for raw in genres:
        if not raw:
            continue

        genre = str(raw).strip()
        if not genre:
            continue

        normalized = genre.lower()
        mapped_names = GENRE_ALIASES.get(normalized, [genre])

        for mapped_name in mapped_names:
            symbol = GENRE_SYMBOLS.get(mapped_name)
            if symbol:
                add_tag(symbol)
                continue

            lowered_name = mapped_name.lower()
            if "folk" in lowered_name:
                add_tag(GENRE_SYMBOLS["Folk"])
            if "world" in lowered_name:
                add_tag(GENRE_SYMBOLS["World"])
            if "country" in lowered_name:
                add_tag(GENRE_SYMBOLS["Country"])

    return " ".join(tags) if tags else None

# ---------------------------------------------------------------------------
def setup_gemini():
    return genai.Client(api_key=GEMINI_API_KEY)

ACCEPTED_CONDITIONS = [
    "Near Mint",
    "Very Good",
    "Good",
    "Poor",
]

GEMINI_PROMPT = """
You are an expert vinyl record analyst. Examine this image of a vinyl record or its sleeve/cover.

Use only one of these physical condition labels when you answer: Near Mint, Very Good, Good, Poor.

Definitions:
- Near Mint: Looks to have never been played.
- Very Good: Light signs of use.
- Good: Used and played starting to show scratches.
- Poor: Rough, cracked, or just bad condition.

Extract the following information and return it as valid JSON ONLY (no markdown, no extra text):
{
"artist": "Artist or band name, or null if unreadable",
"album": "Album or record title, or null if unreadable",
"catalog_number":"Catalog number written in sharpie on a colored dot sticker in the top left corner of the record (e.g. 'RS-1', 'MCA-1234'), or null if none",
"label": "Record label name (e.g. 'Columbia', 'Blue Note'), or null",
"condition": "One of: Near Mint, Very Good, Good, Poor, or null if uncertain",
"comments": "Only handwritten notes written directly below the word 'Comments' on the front white label. Return only that note text and nothing else. Null if none."
}

Be concise. For condition, assess scratches, scuffs, label damage, and sleeve wear.
If the image shows both the record and sleeve, assess both.
"""


def image_part_for_path(image_path: Path) -> types.Part:
    mime_types = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".bmp": "image/bmp",
        ".tiff": "image/tiff",
    }
    mime_type = mime_types.get(image_path.suffix.lower(), "image/jpeg")
    with image_path.open("rb") as image_file:
        image_bytes = image_file.read()
    return types.Part.from_bytes(data=image_bytes, mime_type=mime_type)

GEMINI_TIMEOUT_SECONDS = 60

def analyze_image_with_gemini(model, image_path: Path) -> dict:
    """Send image to Gemini Flash and extract record info."""
    try:
        time.sleep(GEMINI_DELAY_SECONDS)  # Respect rate limit
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(
                model.models.generate_content,
                model="gemini-2.5-flash",
                contents=[GEMINI_PROMPT, image_part_for_path(image_path)],
                config=types.GenerateContentConfig(response_mime_type="application/json"),
            )
            response = future.result(timeout=GEMINI_TIMEOUT_SECONDS)
        text = response.text.strip()

        # Strip markdown code fences if present
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]

        return json.loads(text)

    except json.JSONDecodeError:
        print(f"  ⚠ Gemini returned non-JSON for {image_path.name}, storing raw text.")
        return {"artist": None, "album": None, "catalog_number": None,
                "label": None, "condition": None, "comments": response.text[:300]}
    except concurrent.futures.TimeoutError:
        print(f"  ✗ Gemini timed out after {GEMINI_TIMEOUT_SECONDS}s for {image_path.name}, skipping.")
        return {"artist": None, "album": None, "catalog_number": None,
                "label": None, "condition": None, "comments": "ERROR: Gemini timeout"}
    except Exception as e:
        print(f"  ✗ Gemini error for {image_path.name}: {e}")
        return {"artist": None, "album": None, "catalog_number": None,
                "label": None, "condition": None, "comments": f"ERROR: {e}"}


def ai_fallback_release_year(model, artist: str | None, album: str | None, label: str | None = None) -> str | None:
    """Use a brief Gemini text lookup when Discogs does not return a year."""
    if not artist and not album:
        return None

    prompt = (
        "Find the likely original release year for this vinyl record and return JSON only. "
        "If uncertain, return null.\n"
        f"Artist: {artist or 'null'}\n"
        f"Album: {album or 'null'}\n"
        f"Label: {label or 'null'}\n"
        "Response format: {\"release_year\": 1977, \"confidence\": \"high|medium|low\"}"
    )

    try:
        time.sleep(GEMINI_DELAY_SECONDS)
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(model.models.generate_content, model="gemini-2.5-flash", contents=prompt)
            response = future.result(timeout=GEMINI_TIMEOUT_SECONDS)
        text = (response.text or "").strip()

        if text.startswith("```"):
            parts = text.split("```")
            if len(parts) > 1:
                text = parts[1]
                if text.startswith("json"):
                    text = text[4:]
                text = text.strip()

        payload = json.loads(text)
        year = payload.get("release_year")

        if isinstance(year, str):
            year = year.strip()
            if year.isdigit():
                year = int(year)

        if isinstance(year, int) and 1900 <= year <= 2100:
            return f"-{year}"

        return None
    except concurrent.futures.TimeoutError:
        print(f"  ⚠ AI fallback year lookup timed out after {GEMINI_TIMEOUT_SECONDS}s, skipping.")
        return None
    except Exception as e:
        print(f"  ⚠ AI fallback year lookup failed: {e}")
        return None


def normalize_comments(comments: str | None) -> str | None:
    if not comments:
        return None
    normalized = " ".join(str(comments).split())
    if not normalized:
        return None
    lower = normalized.lower()
    if lower in ("none", "no comment", "no comments", "n/a", "na", "not applicable", "null", "nil", "nothing"):
        return None
    return normalized


def drop_columns_case_insensitive(df: pd.DataFrame, names: set[str]) -> pd.DataFrame:
    """Drop any columns whose normalized names match one of the provided names."""
    columns_to_drop = [
        column_name
        for column_name in df.columns
        if str(column_name).strip().lower() in names
    ]
    return df.drop(columns=columns_to_drop, errors="ignore")


def search_discogs(artist: str, album: str, catalog_number: str = None) -> dict:
    """
    Search Discogs for authoritative metadata.
    Returns dict with release_date, genre, style, country, discogs_url.
    """
    empty = {"release_date": None, "genre": None, "style": None,
             "country": None, "discogs_url": None}

    headers = {
        "Authorization": f"Discogs token={DISCOGS_TOKEN}",
        "User-Agent": "RecordCatalogScript/1.0"
    }

    # Build query — prefer catalog number if available (most precise)
    params = {}
    if catalog_number:
        params = {"catno": catalog_number, "type": "release"}
    elif artist and album:
        params = {"artist": artist, "release_title": album, "type": "release"}
    elif artist:
        params = {"artist": artist, "type": "release"}
    else:
        return empty

    try:
        time.sleep(DISCOGS_DELAY_SECONDS)  # Respect rate limit
        r = requests.get(
            "https://api.discogs.com/database/search",
            params=params,
            headers=headers,
            timeout=10
        )
        r.raise_for_status()
        results = r.json().get("results", [])

        if not results:
            # Fallback: try just artist + album without catalog number
            if catalog_number and (artist or album):
                return search_discogs(artist, album, catalog_number=None)
            return empty

        top = results[0]
        return {
            "release_date": f"-{top.get('year')}" if top.get("year") else None,
            "genre":        map_genres_to_symbols(top.get("genre", [])),
            "style":        ", ".join(top.get("style", [])),
            "country":      top.get("country"),
            "discogs_url":  f"https://www.discogs.com{top.get('uri', '')}"
        }

    except requests.HTTPError as e:
        print(f"  ⚠ Discogs HTTP error: {e}")
        return empty
    except Exception as e:
        print(f"  ⚠ Discogs error: {e}")
        return empty

def process_folder(image_folder: str, output_excel: str):
    folder = Path(image_folder)
    if not folder.exists():
        raise FileNotFoundError(f"Image folder not found: {image_folder}")

    images = [f for f in sorted(folder.iterdir())
              if f.suffix.lower() in IMAGE_EXTENSIONS]

    if not images:
        print(f"No supported images found in {image_folder}")
        return

    output_path = Path(output_excel)
    processed_filenames = set()
    existing_df = None

    # Load any existing Excel workbooks in the same output folder to avoid reprocessing images.
    if output_path.parent.exists():
        excel_files = sorted(output_path.parent.glob("*.xlsx"))
        for excel_file in excel_files:
            try:
                df_existing = pd.read_excel(excel_file, header=None, engine="openpyxl")
                if not df_existing.empty and str(df_existing.iloc[0, 0]).strip() == "Filename":
                    df_existing.columns = df_existing.iloc[0]
                    df_existing = df_existing.iloc[1:].reset_index(drop=True)
                elif (not df_existing.empty and len(df_existing.columns) <= len(OUTPUT_COLUMNS)
                      and Path(str(df_existing.iloc[0, 0])).suffix.lower() in IMAGE_EXTENSIONS):
                    df_existing.columns = OUTPUT_COLUMNS[:len(df_existing.columns)]
                if "Filename" in df_existing.columns:
                    for name in df_existing["Filename"].dropna():
                        normalized_name = normalize_filename_for_match(str(name))
                        if normalized_name:
                            processed_filenames.add(normalized_name)
                    print(f"Loaded {len(df_existing)} records from {excel_file.name}")
                else:
                    print(f"Skipping {excel_file.name}: no 'Filename' column found.")

                if excel_file == output_path and "Filename" in df_existing.columns:
                    existing_df = df_existing
            except Exception as e:
                print(f"Warning: unable to read {excel_file.name}: {e}")

    if processed_filenames:
        print(f"Found {len(processed_filenames)} already-processed image(s) in existing Excel file(s).\n")
    else:
        print("No existing processed records found. Starting fresh.\n")

    print(f"Found {len(images)} image(s). Starting processing...\n")

    model = setup_gemini()
    rows = []

    for i, img_path in enumerate(images, 1):
        normalized_image_name = normalize_filename_for_match(img_path.name)
        if normalized_image_name in processed_filenames and not RERUN_EXISTING_ONCE:
            print(f"[{i}/{len(images)}] {img_path.name} - already processed, skipping.")
            continue

        print(f"[{i}/{len(images)}] {img_path.name}")

        # Step 1: Vision analysis
        print("  → Gemini: analysing image...")
        gemini_data = analyze_image_with_gemini(model, img_path)
        artist_raw = gemini_data.get("artist")
        album_raw = gemini_data.get("album")
        cat_num  = gemini_data.get("catalog_number")
        label = gemini_data.get("label")
        condition = gemini_data.get("condition")
        comments  = normalize_comments(gemini_data.get("comments"))

        # Normalize values
        artist = f'"{artist_raw.title()}"' if artist_raw else None
        album = f'"{album_raw.title()}"' if album_raw else None
        comments = f"-{comments.replace('-', '~')}-" if comments else None

        if condition:
            normalized = str(condition).strip().title()
            if "near mint" in normalized.lower() or normalized == "Mint":
                condition = "Near Mint"
            elif "very good" in normalized.lower():
                condition = "Very Good"
            elif normalized.lower() == "good":
                condition = "Good"
            elif "poor" in normalized.lower() or "bad" in normalized.lower() or "rough" in normalized.lower():
                condition = "Poor"
            else:
                condition = None
        else:
            condition = None

        if condition:
            condition = f'"{condition}"'

        print(f"     Artist: {artist} | Album: {album} | Cat#: {cat_num}")

        # Step 2: Discogs lookup
        print("  → Discogs: fetching metadata...")
        discogs_data = search_discogs(artist_raw, album_raw, cat_num)

        # Fallback: brief AI lookup when Discogs cannot provide release year.
        if not discogs_data.get("release_date"):
            print("  → AI fallback: looking up release year...")
            fallback_year = ai_fallback_release_year(model, artist_raw, album_raw, label)
            if fallback_year:
                discogs_data["release_date"] = fallback_year

        print(f"     Year: {discogs_data['release_date']} | Genre: {discogs_data['genre']}")

        rows.append({
            "Filename":      img_path.name,
            "Artist":        artist,
            "Album":         album,
            "Release Date":  discogs_data["release_date"],
            "Genre":         discogs_data["genre"],
            "Condition":     condition,
            "Comments":      comments,
        })
        print()

    if not rows and existing_df is None:
        print("No new images to process. Existing Excel already contains all found filenames.")
        return

    new_df = pd.DataFrame(rows)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if existing_df is not None:
        final_df = pd.concat([existing_df, new_df], ignore_index=True)
    else:
        final_df = new_df

    # Keep one row per image filename in case older runs created duplicates.
    if "Filename" in final_df.columns:
        final_df["_filename_key"] = final_df["Filename"].apply(
            lambda value: normalize_filename_for_match(str(value)) if pd.notna(value) else None
        )
        dedupe_keep = "last" if RERUN_EXISTING_ONCE else "first"
        final_df = final_df.drop_duplicates(subset=["_filename_key"], keep=dedupe_keep)
        final_df = final_df.drop(columns=["_filename_key"], errors="ignore")

    final_df = drop_columns_case_insensitive(final_df, {"discogs url", "catalog number", "sticker number"})
    final_df = final_df.reindex(columns=OUTPUT_COLUMNS)

    # Add filename number column for sorting
    final_df["Filename Number"] = final_df["Filename"].apply(extract_filename_number)

    # Sort by filename number (smallest to largest), then by filename
    final_df = final_df.sort_values(
        ["Filename Number", "Filename"], na_position="last"
    ).reset_index(drop=True)

    # Drop the temporary column
    final_df = final_df.drop(columns=["Filename Number"])

    final_df.to_excel(output_excel, index=False, header=False, engine="openpyxl")

    print(f"✓ Done! {len(rows)} new record(s) written to:\n  {output_excel}")

if __name__ == "__main__":
    if not GEMINI_API_KEY or not DISCOGS_TOKEN:
        raise SystemExit("Set GEMINI_API_KEY and DISCOGS_TOKEN before running the decoder.")
    process_folder(IMAGE_FOLDER, OUTPUT_EXCEL)