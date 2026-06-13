"""
Runtime field metric definitions for dashboards in ElasticSearch.

Each function accepts a `doc` dict with the following possible keys:
    - changes.submitted        : list of datetime
    - reviews.start            : list of datetime
    - reviews.lastChange       : list of datetime
    - reviews.closed           : list of datetime
    - reviews.reviewer         : list of str
    - precommits.start         : list of datetime
    - precommits.finish        : list of datetime
    - precommits.id            : list of str
    - precommits.markedSuccessManually : list of bool
"""

from datetime import timedelta
from metrics.utils import millis_between, remove_weekend_days


def review_time(doc) -> int:
    """
    Calculates the total effective time spent in the review phase across all
    reviews, by considering actual reviewer interaction rather than just the
    initial review start time.

    If a reviewer's last change falls within the review window, that later
    timestamp is used as the effective start.

    Returns: total review time in milliseconds.
    """
    total_time = 0
    for start, last, closed in zip(
        doc['reviews.start'], doc['reviews.lastChange'], doc['reviews.closed']
    ):
        review_start = start
        if last > start and last <= closed:
            review_start = last
        total_time += millis_between(review_start, closed)
    return total_time


def review_delay(doc) -> int:
    """
    Measures how long it took after precommits ended for reviews to end.

    Returns 0 if reviews ended before precommits, and adjusts for weekends
    when the two dates span different days.

    Note: This will always be 0 for SuiteApps as precommits data is missing.

    Returns: delay in milliseconds.
    """
    integration_end = doc['changes.submitted'][0]
    reviews_end = max(doc['reviews.closed'], default=None)
    pccs_end = max(doc['precommits.finish'], default=None)

    # TODO: This will always be 0 as precommits is missing for suiteapps
    if not reviews_end or not pccs_end or pccs_end > reviews_end:
        return 0

    if reviews_end.date() != pccs_end.date():
        weekend_days = remove_weekend_days(pccs_end, reviews_end)
        reviews_end -= timedelta(days=weekend_days)

    return millis_between(pccs_end, reviews_end)


def integration_time(doc) -> int:
    """
    How long it took from the last significant activity (like code review
    updates or precommit starts) to the actual code submission, excluding
    weekends.

    Traces back to the earliest relevant review or precommit activity that
    preceded the submission.

    Returns: integration time in milliseconds.
    """
    integration_end = doc['changes.submitted'][0]
    integration_start = integration_end
    last_code_change = None

    for start, last in zip(doc['reviews.start'], doc['reviews.lastChange']):
        if last > start and (last - start).total_seconds() > 60:
            start = last
        if not last_code_change or start > last_code_change:
            last_code_change = start
        if start < integration_start:
            integration_start = start

    for pcc_start in doc['precommits.start']:
        if pcc_start < integration_start and (
            not last_code_change or pcc_start > last_code_change
        ):
            integration_start = pcc_start

    if integration_start.date() != integration_end.date():
        weekend_days = remove_weekend_days(integration_start, integration_end)
        integration_end -= timedelta(days=weekend_days)

    return millis_between(integration_start, integration_end)


def user_delay(doc) -> int:
    """
    How long a developer took to submit code after automated and manual
    quality checks finished.

    Measured from the latest of reviews closing or precommits finishing,
    up to the final submission, with weekend days excluded.

    Returns: user delay in milliseconds.
    """
    integration_end = doc['changes.submitted'][0]
    reviews_end = max(doc['reviews.closed'], default=None)
    pccs_end = max(doc['precommits.finish'], default=None)

    if not reviews_end and not pccs_end:
        return 0

    user_start = reviews_end or pccs_end

    if user_start.date() != integration_end.date():
        weekend_days = remove_weekend_days(user_start, integration_end)
        integration_end -= timedelta(days=weekend_days)

    return millis_between(user_start, integration_end)


def precommit_total_time(doc) -> int:
    """
    Also referred to as pipelineRunTime.

    Filters out irrelevant or old precommit runs and calculates total time
    spent in valid precommits, starting from a derived integration point
    based on reviews and changes.

    Only precommits that started at or after the effective integration start
    are counted.

    Returns: total precommit run time in milliseconds.
    """
    integration_end = doc['changes.submitted'][0]
    integration_start = integration_end
    last_code_change = None

    for start, last in zip(doc['reviews.start'], doc['reviews.lastChange']):
        if last > start and (last - start).total_seconds() > 60:
            start = last
        if not last_code_change or start > last_code_change:
            last_code_change = start
        if start < integration_start:
            integration_start = start

    for pcc_start in doc['precommits.start']:
        if pcc_start < integration_start and (
            not last_code_change or pcc_start > last_code_change
        ):
            integration_start = pcc_start

    total_time = 0
    for start, end in zip(doc['precommits.start'], doc['precommits.finish']):
        if start >= integration_start:
            total_time += millis_between(start, end)

    return total_time


def pcc_delay(doc) -> int:
    """
    Measures how long precommits took to finish after code reviews ended.

    Returns 0 if reviews ended after precommits, and adjusts for weekends
    when applicable.

    Returns: pcc delay in milliseconds.
    """
    reviews_end = max(doc['reviews.closed'], default=None)
    pccs_end = max(doc['precommits.finish'], default=None)

    if not reviews_end or not pccs_end or reviews_end > pccs_end:
        return 0

    if reviews_end.date() != pccs_end.date():
        weekend_days = remove_weekend_days(reviews_end, pccs_end)
        pccs_end -= timedelta(days=weekend_days)

    return millis_between(reviews_end, pccs_end)


def precommit_marked_success_manually(doc) -> bool:
    """
    Returns True if any precommit in the document was manually marked
    as successful.
    """
    return any(doc.get('precommits.markedSuccessManually', []))


def precommit_count(doc) -> int:
    """
    Determines how many precommits occurred after the effective start of
    the integration phase, considering code review activity and precommit
    timing.

    Returns: count of qualifying precommits.
    """
    integration_end = doc['changes.submitted'][0]
    integration_start = integration_end
    last_code_change = None

    for start, last in zip(doc['reviews.start'], doc['reviews.lastChange']):
        if last > start and (last - start).total_seconds() > 60:
            start = last
        if not last_code_change or start > last_code_change:
            last_code_change = start
        if start < integration_start:
            integration_start = start

    for pcc_start in doc['precommits.start']:
        if pcc_start < integration_start and (
            not last_code_change or pcc_start > last_code_change
        ):
            integration_start = pcc_start

    return sum(1 for pcc_start in doc['precommits.start'] if pcc_start >= integration_start)


def changes_count(doc) -> int:
    """
    Returns the total number of submitted changes.
    """
    return len(doc['changes.submitted'])


def reviewer_count(doc) -> int:
    """
    Returns the number of reviewers involved in the review process.
    """
    return len(doc['reviews.reviewer']) if 'reviews.reviewer' in doc and doc['reviews.reviewer'] else 0


def pcc_grand_total(doc) -> int:
    """
    Returns the total number of precommit runs (regardless of integration phase).
    """
    return len(doc['precommits.id'])
