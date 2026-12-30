# Python Lesson 02 — OOP, JSON, File Handling & Exception Handling

Welcome to the second learning module for **PlayForge AI – Intelligent Game Content Engine**.
In this lesson, you upgrade from standalone dictionaries and functions (Lesson 01) to reusable **classes**, **JSON serialization**, **file persistence**, and safe **exception handling** in [lesson_02.py](../backend/lesson_02.py).

No external packages or AI APIs are used—everything runs on Python 3.12's standard library.

---

## 1. Object-Oriented Programming (OOP)

### What are Classes and Objects?
- A **class** is a blueprint that groups data (attributes) and behavior (methods) together.
- An **object** (or *instance*) is a concrete item built from that blueprint.

In Lesson 01, every game idea was a plain dictionary. If you misspelled a key like `"gnere"`, Python wouldn't catch it until later. With a `GameIdea` class, every game idea follows the exact same structure and validates its fields immediately.

### Constructor (`__init__`) and Instance Attributes
```python
class GameIdea:
    def __init__(self, title, genre, max_players, setting, core_mechanic, goal, tone="Balanced"):
        self.title = title.strip()
        self.genre = genre.strip()
        self.max_players = max_players
        ...
```
- `__init__` runs automatically when you call `GameIdea(...)`.
- `self` refers to the specific object being created or used.
- `self.title`, `self.genre`, etc., are **instance attributes**—each object keeps its own values.

### Important Methods in `GameIdea`
| Method | Purpose |
| --- | --- |
| `__init__(...)` | Validates inputs and initializes a new `GameIdea` object. |
| `get_mode()` | Returns `"Single-Player"` or `"Multiplayer (Up to N players)"`. |
| `to_dict()` | Converts the object into a plain Python `dict` (ready for JSON). |
| `to_json(indent=2)` | Serializes the object directly into a formatted JSON string. |
| `from_dict(data)` | `@classmethod` that builds and validates a `GameIdea` from a `dict`. |
| `from_json(raw_json)` | `@classmethod` that parses a JSON string and returns a `GameIdea`. |
| `format_summary()` | Returns a human-readable, multi-line text summary. |
| `__repr__()` | Returns a clear developer-friendly string when printing/debugging objects. |

### Why PlayForge AI Needs OOP
As PlayForge AI grows, you will model entities like `GameIdea`, `Character`, `Quest`, and `WorldLore`. Classes make those entities predictable, self-validating, and easy to convert into API payloads or database records.

---

## 2. JSON Handling

### What is JSON?
**JSON** (JavaScript Object Notation) is a lightweight, human-readable text format for structured data. It is the standard language for web APIs, configuration files, and structured outputs from AI models (LLMs).

### Converting Between Python and JSON
Python's built-in `json` module handles both directions:
- **Serialize (Python → JSON):** `json.dumps(data, indent=2)` returns a JSON string.
- **Deserialize (JSON → Python):** `json.loads(raw_json)` parses a JSON string into a Python `dict` or `list`.

```python
idea_json = sample_idea.to_json()         # Object -> dict -> JSON string
restored = GameIdea.from_json(idea_json)  # JSON string -> dict -> Object
```

### Handling Invalid JSON Safely
When parsing JSON from a file, user, or AI model, the text might be malformed (for example, a trailing comma or cut-off response). `parse_game_idea_json()` catches `json.JSONDecodeError` and raises a clear `ValueError` with the exact line and column of the problem—never silently ignoring corrupt data.

---

## 3. File Handling

Python's `pathlib.Path` makes working with file paths clean across macOS, Linux, and Windows:
- `file_path.parent.mkdir(parents=True, exist_ok=True)` ensures `data/` exists before saving.
- `json.dump(payload, file_handle, indent=2)` writes a list of dictionaries directly to a UTF-8 file.
- `file_path.read_text(encoding="utf-8")` reads the entire text file cleanly.

In `backend/lesson_02.py`, saved ideas live in `data/game_ideas.json`. By default, `save_game_ideas(..., overwrite=False)` refuses to overwrite an existing file so user data stays safe.

---

## 4. Exception Handling (`try` / `except` / `else` / `finally`)

Errors happen in real programs—missing files, broken JSON, or bad input. Python gives you four structured blocks:

```python
try:
    # Code that might raise an error
    file_handle = file_path.open("w", encoding="utf-8")
    json.dump(payload, file_handle, indent=2)
except OSError as error:
    # Runs ONLY if a matching exception occurs
    print(f"[Error] Could not save: {error}")
    raise
else:
    # Runs ONLY if NO exception occurred in try
    print("[Saved] Success!")
finally:
    # ALWAYS runs, whether an error occurred or not
    if file_handle is not None:
        file_handle.close()
```

**Best practice:** Catch specific exceptions (`FileNotFoundError`, `json.JSONDecodeError`, `ValueError`, `OSError`) instead of bare `except:`, and avoid silently swallowing errors.

---

## 5. How PlayForge AI Connects These Concepts

1. Future AI APIs will return structured **JSON** representing game ideas, characters, or quests.
2. Your backend will parse and validate that JSON into **OOP objects** like `GameIdea`.
3. **File handling** (and later a database) lets users save, reload, and manage their generated content.
4. **Exception handling** ensures missing files or malformed AI responses produce helpful errors instead of crashing the server.

---

## 6. Running the Program

From the `PlayForgeAI` project root:

```bash
.venv/bin/python backend/lesson_02.py
```

The first run creates `data/game_ideas.json` with three sample game ideas, loads them back from disk, displays their summaries, and demonstrates handled errors for a missing file and invalid JSON.

---

## 7. Practice Exercises

1. **Create your own `GameIdea`:** Add a 4th game idea to `build_sample_ideas()` in a copy or experiment script and print its `get_mode()` and `to_json()`.
2. **Add a `difficulty` attribute:** Extend `GameIdea` with `difficulty: str = "Normal"`, validate it against `("Easy", "Normal", "Hard")`, and include it in `REQUIRED_FIELDS`, `to_dict()`, `from_dict()`, and `format_summary()`.
3. **Add a `search_by_genre()` function:** Write a function that takes `ideas: list[GameIdea]` and `genre: str` and returns only the matching `GameIdea` objects (case-insensitive).
4. **Handle invalid schema in JSON:** Pass a valid JSON string that is missing `"goal"` (e.g., `'{"title": "X", "genre": "Sci-Fi"}'`) to `parse_game_idea_json()` and verify the `ValueError` message lists every missing field.
5. **Save a single idea to its own file:** Write a helper function `save_single_idea(idea: GameIdea, file_path: Path)` that saves one `GameIdea` object as a JSON object (not a list) and loads it back with `GameIdea.from_json()`.
