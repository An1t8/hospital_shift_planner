# Hospital Shift Planner

A Python console app for planning 12-hour day and night shifts. Each doctor can work at most one shift per date. The scheduling rules are educational examples.

School project by Anita Tomečková (An1t8). OpenAI ChatGPT/Codex assisted with code, testing and documentation.

## Quick start

Use Python 3.9 or newer. The app uses only the standard library. Run these commands from the project folder with write access to `logs/` and `results/`.

| Task | macOS | Windows 11 |
| --- | --- | --- |
| Start the app | `python3 src/main.py` | Double-click `start.bat` or run `py -3 src\main.py` |
| Load another file | `python3 src/main.py config/practice.json` | `py -3 src\main.py config\practice.json` |
| Run tests | `python3 -m unittest discover -s tests -v` | `py -3 -m unittest discover -s tests -v` |

The app loads [hospital.json](config/hospital.json) and waits for a command. Try `CRITICAL`, then `START`. When `STATUS` shows `FINISHED`, enter `RESULTS`. The default example has **6 schedules**.

## Commands

Commands are case-insensitive.

| Command | Action |
| --- | --- |
| `START` | Search using the loaded settings. |
| `STATUS` | Show the state, elapsed time, total results, worker IDs and counts. |
| `PAUSE` / `RESUME` | Pause workers at their next checkpoint or continue. Confirm `PAUSED` with `STATUS`. |
| `RESTART` | Stop the current run and start over with the same settings. |
| `RESULTS` | Preview up to 10 schedules and show the CSV folder. |
| `CRITICAL` | Check staffing without starting or changing the search. |
| `RELOAD` | Read the same file again. Valid changes end the current run. Enter `START` to use them. Invalid input keeps the previous settings. |
| `HELP` | Show the menu. |
| `EXIT` | Stop all workers and close the app. |

### Staffing report

`CRITICAL` subtracts required doctors from available doctors for each shift. A positive reserve gives `OK`, zero gives `CRITICAL` and a negative reserve gives `SHORTAGE`. The report also checks whether enough **different** doctors can cover the day and night shifts together. Even with spare staff, qualifications, pairings or rest rules may prevent a valid schedule.

## Configuration

Edit a UTF-8 JSON file and use dates in `YYYY-MM-DD` format. A minimal example is shown below.

```json
{
  "hospital_name": "Rosewood Medical Center",
  "start_date": "2027-02-01",
  "days": 1,
  "doctors": [
    {"doctor_id": 1, "name": "Georgia Greene"},
    {"doctor_id": 2, "name": "Hazel Hartley"}
  ],
  "shifts": {"day": 1, "night": 1}
}
```

All five top-level fields above are required. Use a positive number of days and a unique positive integer `doctor_id` for each doctor. Set a shift count to zero to disable it.

| Search mode | Behavior |
| --- | --- |
| `"mode": "ALL"` | Find every valid schedule. This is the default. |
| `"mode": "LIMIT", "limit": 10` | Find up to 10 distinct schedules across all workers. |
| `"mode": "TIMEOUT", "timeout": 30` | Search for up to 30 seconds, including startup and pauses. |

Use positive integers for `limit`, `timeout` and `processes`. The default worker cap is 2. A search may finish before reaching its limit.

### Staffing and doctor rules

- `weekend_shifts` changes Saturday and Sunday staffing. `shift_overrides` maps dates to staffing counts and takes priority. Omitted counts stay unchanged.
- `required_qualifications` lists skills each team must cover by shift type. `weekend_only_pairs` lists doctor ID pairs such as `[[1, 2]]` who can work together only on weekends.

Each doctor can have the following optional settings.

| Fields | Meaning |
| --- | --- |
| `unavailable_weekdays`, `available_dates`, `unavailable_dates` | Weekday exclusions (Monday 0 to Sunday 6), exceptions to weekday exclusions, and absolute days off. |
| `allowed_shifts`, `availability_periods` | Both shift types are allowed by default. Each period can restrict them further. For leave, use `{"start":"2027-02-08","end":"2027-02-14","allowed_shifts":[]}`. Both dates are included. |
| `min_shifts`, `max_shifts` | Total limits. Minimums default to 0 and maximums to unlimited. |
| `min_weekly_shifts`, `max_weekly_shifts`, `min_weekly_day_shifts`, `min_weekly_night_shifts` | Limits per Monday–Sunday week, including partial weeks. |
| `rest_after_night`, `consecutive_nights_allowed`, `max_consecutive_days` | Set the first to true to prevent next-day day shifts, the second to false to prevent consecutive nights, or specify a positive work streak limit. |
| `qualifications`, `must_work_with`, `cannot_work_with` | Skills, colleague IDs requiring at least one match, and IDs excluded from the same team. |
| `preferred_shifts` | Try preferred shift types first. CSV scores count matches. The search does not guarantee an optimal score. |

## Examples

| Configuration | Expected result |
| --- | --- |
| [Simple shifts](examples/VO1_simple.json) | 4 distinct schedules |
| [Rest after night shifts](config/practice.json) | 32 schedules |
| [Individual availability](examples/VT2_availability.json) | 4,066,278 schedules in ALL mode, about 457 MB of CSV |
| [Qualifications and pairs](examples/VU3_qualifications.json) | 10 schedules in LIMIT mode |
| [Changing availability](examples/O4V_changes.json) | 1 schedule for 28 days |
| [Staff shortage](examples/R5X_staff_shortage.json) | No solution. Friday needs 4 different doctors and has 2. |

## Search and output

The scheduler builds a schedule one shift at a time and backtracks to try other teams. Workers split the first branching choice by team index. Shared signals control pauses and shutdown. A lock protects the result limit across processes.

Each run creates a folder in `results/` with one CSV per worker. Each row represents a schedule, with a preference score followed by one column per shift. Result order can vary. Each process records its activity in `logs/`.

Large searches can fill the disk. Try `LIMIT` first. If a timeout or interruption ends a search with zero results, a solution may still exist.
