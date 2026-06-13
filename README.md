# developerprod4git

Runtime field metric definitions for dashboards in ElasticSearch.

## Overview

This repo contains Python implementations of the runtime fields computed at index time for developer productivity dashboards. These fields are derived from code review, precommit, and submission event data.

## Fields

| Field | Description |
|---|---|
| `review_time` | Total effective time spent in the review phase across all reviews |
| `review_delay` | How long after precommits ended for reviews to end |
| `integration_time` | Time from last significant activity to code submission, excluding weekends |
| `user_delay` | Time a developer took to submit after all checks finished |
| `precommit_total_time` | Total time spent in valid precommit runs (pipelineRunTime) |
| `pcc_delay` | How long precommits took to finish after code reviews ended |
| `precommit_marked_success_manually` | Whether any precommit was manually marked as successful |
| `precommit_count` | Number of precommits after the effective integration start |
| `changes_count` | Total number of submitted changes |
| `reviewer_count` | Number of reviewers involved |
| `pcc_grand_total` | Total number of precommit runs |

## Structure

```
developerprod4git/
├── metrics/
│   ├── __init__.py       # Public exports
│   ├── fields.py         # All metric function definitions
│   └── utils.py          # Shared helpers (millis_between, remove_weekend_days)
└── tests/
    └── test_fields.py    # Unit tests using documented sample data
```

## Usage

```python
from metrics import review_time, integration_time, user_delay

doc = {
    'changes.submitted': [...],
    'reviews.start': [...],
    'reviews.lastChange': [...],
    'reviews.closed': [...],
    'precommits.start': [...],
    'precommits.finish': [...],
}

print(review_time(doc))       # milliseconds
print(integration_time(doc))  # milliseconds
print(user_delay(doc))        # milliseconds
```

## Running Tests

```bash
python -m unittest discover tests
```

## Notes

- All time values are returned in **milliseconds**.
- Weekend days are excluded from time calculations where noted.
- `review_delay` will always return `0`  as precommit data is not available.
