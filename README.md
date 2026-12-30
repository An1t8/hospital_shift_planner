# Hospital Shift Planner

Plan 12-hour day and night shifts with at most one assignment per doctor per date.
School project by Anita Tomečková (An1t8), developed with OpenAI ChatGPT/Codex assistance for code, testing and documentation. Scheduling rules are educational models.

## Run without an IDE

Use Python 3.9+ with the standard library. From the project folder run
`python3 src/main.py` on macOS or `py -3 src\main.py` on Windows 11.
On Windows you can also double-click `start.bat`. The project needs write access to `logs/` and `results/`.

The app loads [config/hospital.json](config/hospital.json) and waits. Enter `START`, check `STATUS`, then enter `RESULTS` and `EXIT`. The supplied Friday–Saturday example has **6** schedules.
To use another file, append its path, e.g. `python3 src/main.py examples/VO1_simple.json`.

| Command | Action |
| --- | --- |
| START / RESTART | Start with the loaded settings / cancel and start over. |
| STATUS | Show state, time, total, process IDs and per-worker counts. |
| PAUSE / RESUME | Pause at a checkpoint / continue. Wait for PAUSED to confirm. |
| RESULTS | Preview up to 10 schedules and show the CSV folder. |
| DIAGNOSE | Check for staffing shortages and obvious rule conflicts. |
| ABSENT 3 | Check staffing without doctor 3 for the whole period, without changing the search. |
| RELOAD | Read the same file again. Valid changes stop the old run. Use START to apply them. Invalid input keeps the previous settings. |
| STOP / EXIT | Stop workers and keep saved results / close the app. HELP shows the menu. |

## Configuration

Save UTF-8 JSON with dates in `YYYY-MM-DD` format. Required fields are `hospital_name`, `start_date`, positive `days`, `doctors` and `shifts` (e.g. `{"day":2,"night":1}`). Zero disables a shift.

- `mode` defaults to `ALL` (exhaustive). `LIMIT` takes a positive integer `limit` for the whole run. `TIMEOUT` takes positive integer `timeout` seconds, including startup and pauses. `processes` caps workers (default 2).
- `weekend_shifts` overrides Saturday/Sunday counts. `shift_overrides` maps dates to counts and wins over both defaults. Omitted counts stay unchanged.
- `required_qualifications` maps shift types to skills the team must cover. `weekend_only_pairs` lists ID pairs such as `[[1,2]]` forbidden together on weekdays.

Each doctor needs a unique positive integer `id` and a `name`. All fields below are optional.

| Fields | Meaning |
| --- | --- |
| `unavailable_weekdays`, `available_dates`, `unavailable_dates` | Weekday exclusions (Monday 0 to Sunday 6), exceptions to weekday exclusions, absolute days off. |
| `allowed_shifts`, `availability_periods` | Allowed types (default both). Each period further restricts them, e.g. `{"start":"2027-02-08","end":"2027-02-14","allowed_shifts":[]}` means leave, both dates included. |
| `min_shifts`, `max_shifts` | Total limits. Minimums default to 0, maximums to unlimited. |
| `min_weekly_shifts`, `max_weekly_shifts`, `min_weekly_day_shifts`, `min_weekly_night_shifts` | Per Monday–Sunday week, including partial weeks. |
| `rest_after_night`, `consecutive_nights_allowed`, `max_consecutive_days` | Set the first to true to prevent next-day day shifts, the second to false to prevent consecutive nights, or specify a positive work streak limit. |
| `qualifications`, `must_work_with`, `cannot_work_with` | Skills, IDs of colleagues (at least one if listed), and IDs excluded from the same shift. |
| `preferred_shifts` | Try these types first, e.g. `["night"]`. CSV scores count matches. Search does not guarantee an optimal score. |

## Examples and checks

| File in [examples](examples/) | Expected result |
| --- | --- |
| VO1_simple.json | 4 distinct schedules |
| VT2_availability.json | 4,066,278 schedules, about 457 MB of CSV |
| VU3_qualifications.json | 10 schedules with qualified teams |
| O4V_changes.json | 1 schedule for 28 days |
| R5X_staff_shortage.json | No solution. Friday needs 4 different doctors and has 2. |

Run `python3 -m unittest discover -s tests -v` (Windows: `py -3 -m unittest discover -s tests -v`).

## How it works

`main.py` controls the menu. `config.py` validates input. `models.py` and `shift_generator.py` build shifts and doctors. `rules.py` checks teams and histories. `diagnostics.py` detects some conflicts before search.

`scheduler.py` tries teams by backtracking. At the first choice with spare candidates, worker i searches combinations whose index modulo the worker count equals i. `parallel.py` uses spawned processes, shared events for pause/stop and a lock for the global limit. `logger.py` records each process separately.

Each run streams one CSV per worker to its own folder in `results/`. Rows are schedules, columns are shifts. Result order varies. Large searches can exhaust disk space, so try LIMIT first. A timeout, manual stop or an inconclusive diagnostic cannot prove there is no solution.
