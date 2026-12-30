"""
PlayForge AI - Lesson 02: OOP, JSON, File Handling & Exceptions
===============================================================
A beginner-friendly module built with pure Python (standard library only).
No external packages or AI APIs are used.

Concepts covered:
- Classes and objects (`GameIdea`)
- Constructors (`__init__`), instance attributes, and methods
- JSON serialization (`json.dumps`) and deserialization (`json.loads`)
- Reading and writing files safely with `pathlib.Path` and `with open(...)`
- Exception handling with `try` / `except` / `else` / `finally`
"""

import json
from pathlib import Path

# Dedicated directory inside the project for saved game idea data
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_DATA_FILE = DATA_DIR / "game_ideas.json"

REQUIRED_FIELDS = (
    "title",
    "genre",
    "max_players",
    "setting",
    "core_mechanic",
    "goal",
    "tone",
)


# ==============================================================================
# 1. OBJECT-ORIENTED PROGRAMMING (OOP)
# ==============================================================================
# A class is a blueprint for creating objects.
# Each object (instance) created from GameIdea holds its own data (attributes)
# and shares behavior (methods) defined on the class.

class GameIdea:
    """Represents a single structured game concept in PlayForge AI."""

    def __init__(
        self,
        title: str,
        genre: str,
        max_players: int,
        setting: str,
        core_mechanic: str,
        goal: str,
        tone: str = "Balanced",
    ) -> None:
        """
        Constructor method called automatically when creating a GameIdea object.
        Validates basic fields and stores them as instance attributes.
        """
        if not isinstance(title, str) or not title.strip():
            raise ValueError("title must be a non-empty string.")
        if not isinstance(genre, str) or not genre.strip():
            raise ValueError("genre must be a non-empty string.")
        if isinstance(max_players, bool) or not isinstance(max_players, int) or max_players < 1:
            raise ValueError("max_players must be an integer greater than or equal to 1.")
        for field_name, value in (
            ("setting", setting),
            ("core_mechanic", core_mechanic),
            ("goal", goal),
            ("tone", tone),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field_name} must be a non-empty string.")

        self.title = title.strip()
        self.genre = genre.strip()
        self.max_players = max_players
        self.setting = setting.strip()
        self.core_mechanic = core_mechanic.strip()
        self.goal = goal.strip()
        self.tone = tone.strip()

    def get_mode(self) -> str:
        """Return a human-readable player mode label based on max_players."""
        if self.max_players == 1:
            return "Single-Player"
        return f"Multiplayer (Up to {self.max_players} players)"

    def to_dict(self) -> dict:
        """Convert this GameIdea object into a plain Python dictionary."""
        return {
            "title": self.title,
            "genre": self.genre,
            "max_players": self.max_players,
            "setting": self.setting,
            "core_mechanic": self.core_mechanic,
            "goal": self.goal,
            "tone": self.tone,
        }

    def to_json(self, indent: int = 2) -> str:
        """Serialize this GameIdea object into a formatted JSON string."""
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)

    @classmethod
    def from_dict(cls, data: dict) -> "GameIdea":
        """Create a GameIdea object from a Python dictionary."""
        if not isinstance(data, dict):
            raise ValueError("Game idea data must be a JSON object (dictionary).")

        missing = [field for field in REQUIRED_FIELDS if field not in data]
        if missing:
            raise ValueError(f"Missing required field(s): {', '.join(missing)}")

        return cls(
            title=data["title"],
            genre=data["genre"],
            max_players=data["max_players"],
            setting=data["setting"],
            core_mechanic=data["core_mechanic"],
            goal=data["goal"],
            tone=data["tone"],
        )

    @classmethod
    def from_json(cls, raw_json: str) -> "GameIdea":
        """Parse a JSON string and build a GameIdea object from it."""
        return parse_game_idea_json(raw_json)

    def format_summary(self) -> str:
        """Return a clean, readable text summary of this game idea."""
        return (
            f"Title         : {self.title}\n"
            f"Genre         : {self.genre}\n"
            f"Mode          : {self.get_mode()}\n"
            f"Tone          : {self.tone}\n"
            f"Setting       : {self.setting}\n"
            f"Core Mechanic : {self.core_mechanic}\n"
            f"Main Goal     : {self.goal}"
        )

    def __repr__(self) -> str:
        """Developer-friendly representation shown when printing or debugging lists."""
        return f"GameIdea(title={self.title!r}, genre={self.genre!r}, max_players={self.max_players})"


# ==============================================================================
# 2. JSON HANDLING
# ==============================================================================
# JSON (JavaScript Object Notation) is the standard text format for APIs and AI
# model structured outputs. Python's built-in `json` module converts between:
#   Python dict/list  --json.dumps()-->  JSON string
#   JSON string       --json.loads()-->  Python dict/list

def parse_game_idea_json(raw_json: str) -> GameIdea:
    """
    Safely parse a JSON string into a GameIdea object.

    Raises:
        ValueError: If the text is not valid JSON or does not match the expected schema.
    """
    if not isinstance(raw_json, str):
        raise ValueError("JSON input must be a string.")

    try:
        data = json.loads(raw_json)
    except json.JSONDecodeError as error:
        # Re-raise with clear context instead of silently ignoring the problem
        raise ValueError(f"Invalid JSON format: {error.msg} (line {error.lineno}, column {error.colno})") from error

    return GameIdea.from_dict(data)


# ==============================================================================
# 3. FILE HANDLING & EXCEPTION HANDLING (try / except / else / finally)
# ==============================================================================

def save_game_ideas(ideas: list[GameIdea], file_path: Path = DEFAULT_DATA_FILE, overwrite: bool = False) -> bool:
    """
    Save a list of GameIdea objects to a JSON file.

    Returns:
        bool: True if the file was written, False if skipped to avoid overwriting.
    """
    if not isinstance(ideas, list) or not all(isinstance(item, GameIdea) for item in ideas):
        raise TypeError("ideas must be a list of GameIdea objects.")

    if file_path.exists() and not overwrite:
        print(f"[Info] File already exists, preserving existing data: {file_path}")
        return False

    # Ensure the target directory (e.g., data/) exists before writing
    file_path.parent.mkdir(parents=True, exist_ok=True)
    payload = [idea.to_dict() for idea in ideas]

    file_handle = None
    try:
        file_handle = file_path.open("w", encoding="utf-8")
        json.dump(payload, file_handle, indent=2, ensure_ascii=False)
    except OSError as error:
        # Report the error clearly and re-raise so callers know saving failed
        print(f"[Error] Could not save game ideas to '{file_path}': {error}")
        raise
    else:
        # Runs ONLY when no exception occurred in the `try` block
        print(f"[Saved] Wrote {len(ideas)} game idea(s) to {file_path}")
        return True
    finally:
        # Always runs, whether saving succeeded or raised an error
        if file_handle is not None:
            file_handle.close()


def load_game_ideas(file_path: Path = DEFAULT_DATA_FILE) -> list[GameIdea]:
    """
    Load a list of GameIdea objects from a JSON file.

    Raises:
        FileNotFoundError: If the file does not exist.
        ValueError: If the file contains invalid JSON or invalid game idea data.
    """
    try:
        raw_text = file_path.read_text(encoding="utf-8")
        raw_data = json.loads(raw_text)
    except FileNotFoundError:
        print(f"[Error] File not found: {file_path}")
        raise
    except json.JSONDecodeError as error:
        print(f"[Error] File '{file_path}' contains invalid JSON: {error.msg}")
        raise ValueError(f"Invalid JSON in '{file_path}': {error.msg}") from error
    else:
        if not isinstance(raw_data, list):
            raise ValueError(f"Expected a JSON array (list) in '{file_path}'.")
        return [GameIdea.from_dict(item) for item in raw_data]
    finally:
        print(f"[Cleanup] Finished load attempt for {file_path.name}")


def build_sample_ideas() -> list[GameIdea]:
    """Create a small list of sample GameIdea objects for Lesson 02."""
    return [
        GameIdea(
            title="Starbound Chronicles",
            genre="Sci-Fi",
            max_players=1,
            setting="an abandoned orbital space station",
            core_mechanic="time-loop puzzle solving",
            goal="Restore power to the colony ship before oxygen runs out.",
            tone="Tense and wondrous",
        ),
        GameIdea(
            title="Runefall Guilds",
            genre="Fantasy",
            max_players=4,
            setting="a floating archipelago of ancient temples",
            core_mechanic="spell combination combat",
            goal="Unite three rival guilds to seal an awakening rift.",
            tone="Heroic and mythic",
        ),
        GameIdea(
            title="Neon Vault 2099",
            genre="Cyberpunk",
            max_players=2,
            setting="a rain-soaked neon metropolis in 2099",
            core_mechanic="squad-based tactical stealth",
            goal="Retrieve a stolen memory core from a megacorporation vault.",
            tone="Gritty and fast-paced",
        ),
    ]


def main() -> None:
    """Run the Lesson 02 demonstration end to end."""
    print("=" * 60)
    print("PlayForge AI - Python Learning Module 02")
    print("OOP, JSON, File Handling & Exception Handling")
    print("=" * 60)

    # 1. Create multiple GameIdea objects
    sample_ideas = build_sample_ideas()
    print(f"\nCreated {len(sample_ideas)} GameIdea objects:")
    for idea in sample_ideas:
        print(f"  - {idea!r}")

    # 2. Convert one object to JSON and parse it back
    print("\n--- Single Object JSON Round-Trip ---")
    first_json = sample_ideas[0].to_json()
    print(first_json)
    restored_idea = GameIdea.from_json(first_json)
    print(f"Restored object mode: {restored_idea.get_mode()}")

    # 3. Save all objects to data/game_ideas.json (without overwriting existing data)
    print("\n--- Saving & Loading JSON File ---")
    save_game_ideas(sample_ideas, DEFAULT_DATA_FILE, overwrite=False)

    # 4. Load the saved game ideas and display them
    loaded_ideas = load_game_ideas(DEFAULT_DATA_FILE)
    print(f"\n--- Loaded {len(loaded_ideas)} Game Idea(s) from Disk ---")
    for index, idea in enumerate(loaded_ideas, start=1):
        print(f"\n[Idea #{index}]")
        print(idea.format_summary())

    # 5. Demonstrate safe error handling for missing file and invalid JSON
    print("\n--- Exception Handling Demonstrations ---")
    missing_path = DATA_DIR / "does_not_exist.json"
    try:
        load_game_ideas(missing_path)
    except FileNotFoundError as error:
        print(f"[Caught Expected Error] Missing file handled: {error}")

    bad_json_text = '{"title": "Broken Quest", "genre": "Fantasy",}'  # trailing comma
    try:
        parse_game_idea_json(bad_json_text)
    except ValueError as error:
        print(f"[Caught Expected Error] Invalid JSON handled: {error}")


if __name__ == "__main__":
    main()
