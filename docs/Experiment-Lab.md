# Experiment Lab & Performance Feedback Loop (Module 10)

The **Experiment Lab** enables reproducible comparison of game-content generation variants using both deterministic evaluation scores and real submitted player feedback:

**Experiment → Add Variants → Generate → Evaluate → Collect Feedback → Compare → Iterate**

## 1. Architecture & Data Model

### Tables Added (`alembic/versions/0002_experiment_lab.py`)
- **`experiments`**: `id`, `name`, `description`, `objective`, `status` (`Draft` | `Running` | `Completed` | `Archived`), `created_at`, `updated_at`.
- **`experiment_variants`**: `id`, `experiment_id` (FK → `experiments.id`, `ON DELETE CASCADE`), `name` (unique per experiment), `prompt_template`, `temperature`, `provider` (`sample` | `gemini`), `model`, `config_snapshot` (JSON), `created_at`.
- **`player_feedback`**: `id`, `game_idea_id` (FK → `game_ideas.id`, `ON DELETE CASCADE`), `experiment_id` (nullable FK), `variant_id` (nullable FK), `rating` (`1–5`, DB check constraint), `would_play` (bool), `comment`, `tester_label` (optional, non-identifying), `created_at`.

### Additive Columns (existing rows preserved)
- **`game_ideas`**: `experiment_id`, `variant_id`, `config_snapshot` (nullable).
- **`evaluation_reports`**: `experiment_id`, `variant_id` (nullable).

## 2. Variant Configuration & Reproducibility
When a variant is created, an immutable `config_snapshot` dictionary (`name`, `provider`, `temperature`, `model`, `prompt_template`) is persisted. Every idea generated for that variant copies `config_snapshot` onto `game_ideas`, so historical runs remain reproducible. Completed and Archived experiments lock out new variants and generations (`HTTP 409`).

## 3. Generation & Evaluation Workflow
- Calling `POST /experiments/{experiment_id}/variants/{variant_id}/generate` invokes the variant's configured provider (`sample` or `gemini`) with **no silent fallback** from Gemini to sample.
- The generated idea and its deterministic `EvaluationReport` (evaluated read-only against existing stored ideas) are persisted in a single transaction, both linked to `experiment_id` and `variant_id`.

## 4. Feedback Data Model & Duplicate Policy
- `POST /games/{game_id}/feedback` records real player feedback (`rating` 1–5, `would_play` Yes/No, optional `comment` ≤ 500 chars, optional non-identifying `tester_label` ≤ 80 chars).
- `is_real_feedback` is explicitly `true` for all submitted records.
- **Duplicate policy:** Submitting feedback with the same `tester_label` (case-insensitive) for the same `game_idea_id` returns `HTTP 409 Conflict`. Anonymous submissions (`tester_label` omitted) are accepted without requiring user accounts.

## 5. Metric Definitions & Small-Sample Limitations
Computed per variant in `GET /experiments/{experiment_id}/comparison`:
- **`generated_count`**: count of `game_ideas` for `(experiment_id, variant_id)`.
- **`evaluation_count`** & **`average_evaluation_score`**: count and arithmetic mean of `evaluation_reports.overall_score` (`null` when `evaluation_count == 0`).
- **`evaluation_status_counts`**: counts of `pass`, `needs_improvement`, `fail`.
- **`feedback_count`**, **`average_rating`**, **`would_play_count`**, **`would_play_rate`**: computed strictly from `player_feedback` (`null` when `feedback_count == 0` so missing feedback is never displayed as `0%`).

**Limitation:** Whenever `generated_count < 10` or `feedback_count < 10`, `small_sample_warning` is `true`. Metrics on small samples are descriptive only and do **not** establish statistical significance.

## 6. REST Endpoints
| Method | Endpoint | Description |
| --- | --- | --- |
| `POST` | `/experiments` | Create experiment |
| `GET` | `/experiments` | List experiments (optional `?status=`) |
| `GET` | `/experiments/{experiment_id}` | Details, variants, and generated ideas |
| `PATCH` | `/experiments/{experiment_id}/status` | Update status (`Draft`/`Running`/`Completed`/`Archived`) |
| `POST` | `/experiments/{experiment_id}/variants` | Add variant with immutable snapshot |
| `POST` | `/experiments/{experiment_id}/variants/{variant_id}/generate` | Generate & evaluate idea for variant |
| `GET` | `/experiments/{experiment_id}/comparison` | Variant comparison metrics with sample sizes |
| `POST` | `/games/{game_id}/feedback` | Submit real player feedback |
| `GET` | `/games/{game_id}/feedback` | List feedback for a game idea |
| `GET` | `/experiments/{experiment_id}/feedback` | List feedback for an experiment |

## 7. Running a Complete Sample Experiment
1. Start backend (`.venv/bin/uvicorn backend.api:app --reload`) and frontend (`cd frontend && npm run dev`).
2. Open `http://127.0.0.1:5173/experiments`.
3. Create an experiment (e.g., *Sci-Fi Prompt Test*).
4. Add one or more `sample` variants (no Gemini API key needed).
5. Click **Generate & Evaluate** for each variant.
6. Submit real feedback using the **Submit Real Player Feedback** form.
7. Review side-by-side metrics and sample sizes in the comparison table.
