"""
PlayForge AI - Lesson 01: Python Fundamentals
=============================================
A beginner-friendly game idea generator built with pure Python.
No external packages or AI APIs are used in this module.

Concepts covered:
- Variables
- Strings
- Integers
- Lists
- Dictionaries
- Functions
- Basic input validation
"""

import random

# ==============================================================================
# 1. VARIABLES, STRINGS, AND INTEGERS
# ==============================================================================
# A variable is a named box that stores a value in memory.
# Strings (str) store text inside quotes.
# Integers (int) store whole numbers (no decimals).

app_name = "PlayForge AI"
app_tagline = "Intelligent Game Content Engine"
lesson_number = 1
min_supported_players = 1
max_supported_players = 16


# ==============================================================================
# 2. LISTS
# ==============================================================================
# A list stores an ordered collection of items inside square brackets [].
# Lists are great for storing options such as genres, settings, or mechanics.

available_genres = ["Sci-Fi", "Fantasy", "Mystery", "Cyberpunk", "Survival"]

game_settings = [
    "an abandoned orbital space station",
    "a floating archipelago of ancient temples",
    "a rain-soaked neon metropolis in 2099",
    "a subterranean crystal cavern",
    "a fog-covered coastal village",
]

core_mechanics = [
    "time-loop puzzle solving",
    "resource crafting and base defense",
    "dialogue-driven detective deduction",
    "squad-based tactical stealth",
    "spell combination combat",
]


# ==============================================================================
# 3. DICTIONARIES
# ==============================================================================
# A dictionary stores data as key: value pairs inside curly braces {}.
# Keys act like labels, making it easy to look up specific information.

genre_templates = {
    "Sci-Fi": {
        "title_prefix": "Starbound",
        "tone": "Tense and wondrous",
        "example_goal": "Restore power to the colony ship before oxygen runs out.",
        "target_audience": "Sci-Fi exploration and strategy players aged 12+",
    },
    "Fantasy": {
        "title_prefix": "Runefall",
        "tone": "Heroic and mythic",
        "example_goal": "Unite three rival guilds to seal an awakening rift.",
        "target_audience": "Fantasy RPG and cooperative adventure fans aged 12+",
    },
    "Mystery": {
        "title_prefix": "Hollow",
        "tone": "Suspenseful and atmospheric",
        "example_goal": "Uncover the truth behind a lighthouse keeper's disappearance.",
        "target_audience": "Narrative mystery and deduction players aged 13+",
    },
    "Cyberpunk": {
        "title_prefix": "Chrome",
        "tone": "Gritty and fast-paced",
        "example_goal": "Retrieve a stolen memory core from a megacorporation vault.",
        "target_audience": "Tactical stealth and cyberpunk action players aged 16+",
    },
    "Survival": {
        "title_prefix": "Ashland",
        "tone": "Stark and strategic",
        "example_goal": "Keep your outpost alive through a thirty-day winter storm.",
        "target_audience": "Survival crafting and resource management players aged 13+",
    },
}


# ==============================================================================
# 4. FUNCTIONS & INPUT VALIDATION
# ==============================================================================
# A function is a reusable block of code defined with the `def` keyword.
# It can accept inputs (parameters), validate them, do work, and `return` a result.

def validate_inputs(genre: str, max_players: int) -> str:
    """
    Validate user inputs before generating a game idea.

    Checks:
    - `genre` must be a non-empty string matching a supported genre (case-insensitive).
    - `max_players` must be a whole number (int) between 1 and 16.

    Returns the properly capitalized genre name if valid.
    Raises ValueError if any input is invalid.
    """
    # Check that genre is a string and not blank spaces
    if not isinstance(genre, str) or not genre.strip():
        raise ValueError("Genre must be a non-empty text value.")

    # Normalize the input so "sci-fi" or "  SCI-FI " still matches "Sci-Fi"
    cleaned_genre = genre.strip().lower()
    matched_genre = None

    for supported in available_genres:
        if supported.lower() == cleaned_genre:
            matched_genre = supported
            break

    if matched_genre is None:
        valid_options = ", ".join(available_genres)
        raise ValueError(
            f"Unsupported genre '{genre}'. Choose one of: {valid_options}."
        )

    # In Python, bool is a subclass of int, so we explicitly guard against True/False
    if isinstance(max_players, bool) or not isinstance(max_players, int):
        raise ValueError("Max players must be a whole number (integer).")

    if max_players < min_supported_players or max_players > max_supported_players:
        raise ValueError(
            f"Max players must be between {min_supported_players} and {max_supported_players}."
        )

    return matched_genre


def generate_game_idea(
    genre: str,
    max_players: int = 1,
    seed: int | None = None,
) -> dict:
    """
    Generate a sample game concept dictionary using predefined templates.

    Parameters:
        genre (str): One of the supported genres in `available_genres`.
        max_players (int): Maximum number of players (1 to 16). Defaults to 1.
        seed (int | None): Optional number for reproducible random picks.

    Returns:
        dict: A structured dictionary describing the generated game idea.
    """
    # Step 1: Validate inputs before doing any work
    valid_genre = validate_inputs(genre, max_players)

    # Step 2: Create a local random generator (repeatable if a seed is provided)
    rng = random.Random(seed)

    # Step 3: Look up genre details from our dictionary
    template = genre_templates[valid_genre]

    # Step 4: Pick a setting and core mechanic from our lists
    setting = rng.choice(game_settings)
    mechanic = rng.choice(core_mechanics)

    # Step 5: Decide game mode label based on player count (string)
    player_mode = "Single-Player" if max_players == 1 else f"Multiplayer (Up to {max_players} players)"

    # Step 6: Build and return a dictionary representing the game idea
    idea = {
        "title": f"{template['title_prefix']} Chronicles",
        "genre": valid_genre,
        "mode": player_mode,
        "max_players": max_players,
        "tone": template["tone"],
        "setting": setting,
        "core_mechanic": mechanic,
        "goal": template["example_goal"],
        "target_audience": template["target_audience"],
    }
    return idea


def format_game_idea(idea: dict) -> str:
    """
    Format a game idea dictionary into a clean, readable text summary.
    """
    return (
        f"Title         : {idea['title']}\n"
        f"Genre         : {idea['genre']}\n"
        f"Mode          : {idea['mode']}\n"
        f"Tone          : {idea['tone']}\n"
        f"Setting       : {idea['setting']}\n"
        f"Core Mechanic : {idea['core_mechanic']}\n"
        f"Main Goal     : {idea['goal']}"
    )


def main() -> None:
    """Entry point for running the Lesson 01 demo script."""
    print("=" * 60)
    print(f"{app_name} - {app_tagline}")
    print(f"Python Learning Module {lesson_number}")
    print("=" * 60)
    print(f"Supported Genres: {', '.join(available_genres)}\n")

    # Example 1: Valid single-player Sci-Fi game idea
    print("--- Sample Game Idea #1 ---")
    scifi_idea = generate_game_idea(genre="Sci-Fi", max_players=1, seed=42)
    print(format_game_idea(scifi_idea))
    print()

    # Example 2: Valid multiplayer Fantasy game idea (testing case-insensitive input)
    print("--- Sample Game Idea #2 ---")
    fantasy_idea = generate_game_idea(genre="  fantasy ", max_players=4, seed=7)
    print(format_game_idea(fantasy_idea))
    print()

    # Example 3: Demonstrating basic input validation with invalid inputs
    print("--- Input Validation Examples ---")
    invalid_cases = [
        ("Horror", 2),   # Unsupported genre
        ("Cyberpunk", 0), # Player count too low
        ("Mystery", 32),  # Player count too high
    ]

    for bad_genre, bad_players in invalid_cases:
        try:
            generate_game_idea(genre=bad_genre, max_players=bad_players)
        except ValueError as error:
            print(f"[Caught Error] ({bad_genre}, {bad_players}): {error}")


# This check ensures main() runs only when this file is executed directly,
# not when it is imported into another Python file (like a test script).
if __name__ == "__main__":
    main()
