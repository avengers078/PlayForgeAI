# Python Lesson 01 — Fundamentals with PlayForge AI

Welcome to the first learning module for **PlayForge AI – Intelligent Game Content Engine**.
In this lesson, you build a small, pure-Python game idea generator in [main.py](../backend/main.py) without any AI APIs or third-party packages.

---

## 1. Python Concepts Covered

### Variables
- **What it means:** A variable is a named reference to a value stored in memory. In Python, you assign a value using `=`.
- **Example from our code:**
  ```python
  app_name = "PlayForge AI"
  lesson_number = 1
  ```
- **Why PlayForge AI needs it:** Variables hold configuration values, user choices, and generated content as the program runs.

### Strings (`str`)
- **What it means:** A string is a sequence of text characters enclosed in single (`'...'`) or double (`"..."`) quotes. Python also provides *f-strings* (`f"Hello {name}"`) to embed variables cleanly inside text.
- **Example from our code:**
  ```python
  app_tagline = "Intelligent Game Content Engine"
  f"{app_name} - {app_tagline}"
  ```
- **Why PlayForge AI needs it:** Game titles, genres, settings, tones, stories, and future AI prompts are all represented as strings.

### Integers (`int`)
- **What it means:** An integer is a whole number (positive, negative, or zero) without a decimal point.
- **Example from our code:**
  ```python
  min_supported_players = 1
  max_supported_players = 16
  ```
- **Why PlayForge AI needs it:** Player counts, difficulty levels, quest counts, character stats, and XP rewards are stored as integers.

### Lists (`list`)
- **What it means:** A list is an ordered, changeable collection of items wrapped in square brackets `[]`.
- **Example from our code:**
  ```python
  available_genres = ["Sci-Fi", "Fantasy", "Mystery", "Cyberpunk", "Survival"]
  ```
- **Why PlayForge AI needs it:** Lists store collections of options—supported genres, possible world settings, game mechanics, enemy types, or generated ideas.

### Dictionaries (`dict`)
- **What it means:** A dictionary stores data as `key: value` pairs inside curly braces `{}`. You look up a value by its descriptive key instead of guessing a numeric position.
- **Example from our code:**
  ```python
  genre_templates = {
      "Sci-Fi": {
          "title_prefix": "Starbound",
          "tone": "Tense and wondrous",
          "example_goal": "Restore power to the colony ship before oxygen runs out.",
      },
      ...
  }
  ```
- **Why PlayForge AI needs it:** Structured game objects (and future JSON responses from APIs or LLMs) map naturally to Python dictionaries.

### Functions (`def`)
- **What it means:** A function is a named, reusable block of code that can accept inputs (parameters), perform logic, and return an output.
- **Example from our code:**
  - `validate_inputs(genre, max_players)` — checks that inputs are safe and valid.
  - `generate_game_idea(genre, max_players=1, seed=None)` — builds and returns a structured game idea dictionary.
  - `format_game_idea(idea)` — converts the dictionary into readable text.
  - `main()` — orchestrates the demo output.
- **Why PlayForge AI needs it:** Breaking logic into small, focused functions keeps the backend clean, testable, and ready to turn into API endpoints later.

---

## 2. How the Implemented Code Works

1. **Constants & Sample Data**
   The top of `backend/main.py` defines the app name, tagline, player limits, lists of genres/settings/mechanics, and a `genre_templates` dictionary.
2. **Input Validation (`validate_inputs`)**
   Before creating an idea, the program checks:
   - `genre` is a non-empty string and matches one of the items in `available_genres` (ignoring extra spaces and letter casing, so `"  fantasy "` becomes `"Fantasy"`).
   - `max_players` is a real integer (not `True`/`False`, which Python normally treats as subclasses of `int`) and lies between `1` and `16`.
   - If a check fails, it raises a `ValueError` with a clear error message explaining what went wrong.
3. **Idea Generation (`generate_game_idea`)**
   It calls `validate_inputs`, creates a local `random.Random(seed)` instance so results can be reproduced when a `seed` is passed, looks up the matching genre template, picks a setting and core mechanic, and returns the completed game idea as a dictionary.
4. **Formatting & Running (`format_game_idea` and `main`)**
   `format_game_idea` turns the dictionary into a neatly aligned string. `main()` prints two valid game ideas and then intentionally triggers three invalid inputs inside `try ... except ValueError` blocks so you can see validation working without crashing the program.
5. **The Entry-Point Guard**
   ```python
   if __name__ == "__main__":
       main()
   ```
   This makes sure `main()` runs only when you execute `backend/main.py` directly, not when another file imports functions from it.

---

## 3. Running the Program

From the `PlayForgeAI` project root, run:

```bash
.venv/bin/python backend/main.py
```

(Or, if `.venv` is already activated in your terminal, `python backend/main.py`.)

---

## 4. Practice Exercises

Try these small changes on your own to reinforce what you learned:

1. **Add a new genre:** Add `"Horror"` (or your favorite genre) to both `available_genres` and `genre_templates`, then generate an idea for it in `main()`.
2. **Expand the lists:** Add 2–3 new entries to `game_settings` and `core_mechanics`, and run the program without passing `seed` to see different random combinations.
3. **Add a `difficulty` parameter:** Update `generate_game_idea` to accept `difficulty: str = "Normal"`, validate that it is one of `["Easy", "Normal", "Hard"]`, include it in the returned dictionary, and print it in `format_game_idea`.
4. **Count the genres:** Add a line in `main()` that prints how many genres PlayForge AI supports using Python's built-in `len()` function.
5. **Write a quick test script (bonus):** Inside `tests/`, try importing `generate_game_idea` from `backend.main` and checking that passing `max_players=20` raises a `ValueError`.
