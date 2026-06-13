"""
Unit tests for runtime field metrics.
Each test uses the sample data provided in the field definition documentation.
"""

import unittest
from datetime import datetime
from metrics.fields import (
    review_time,
    review_delay,
    integration_time,
    user_delay,
    precommit_total_time,
    pcc_delay,
    precommit_marked_success_manually,
    precommit_count,
    changes_count,
    reviewer_count,
    pcc_grand_total,
)


class TestReviewTime(unittest.TestCase):
    def test_sample(self):
        doc = {
            'reviews.start': [datetime(2025, 6, 5, 10, 0), datetime(2025, 6, 5, 14, 0)],
            'reviews.lastChange': [datetime(2025, 6, 5, 11, 0), datetime(2025, 6, 5, 13, 0)],
            'reviews.closed': [datetime(2025, 6, 5, 12, 0), datetime(2025, 6, 5, 16, 0)],
        }
        # Review 1: 11:00–12:00 = 1hr; Review 2: 14:00–16:00 = 2hr => 3hr total
        self.assertEqual(review_time(doc), 10_800_000)


class TestReviewDelay(unittest.TestCase):
    def test_sample(self):
        doc = {
            'changes.submitted': [datetime(2025, 6, 5, 14, 0)],
            'reviews.closed': [datetime(2025, 6, 1, 16, 0), datetime(2025, 6, 3, 18, 0)],
            'precommits.finish': [datetime(2025, 6, 3, 10, 0)],
        }
        # pccs_end=10:00, reviews_end=18:00, same day => 8hrs
        self.assertEqual(review_delay(doc), 28_800_000)

    def test_returns_zero_when_pccs_after_reviews(self):
        doc = {
            'changes.submitted': [datetime(2025, 6, 5, 14, 0)],
            'reviews.closed': [datetime(2025, 6, 3, 10, 0)],
            'precommits.finish': [datetime(2025, 6, 3, 18, 0)],
        }
        self.assertEqual(review_delay(doc), 0)


class TestIntegrationTime(unittest.TestCase):
    def test_sample(self):
        doc = {
            'changes.submitted': [datetime(2025, 6, 5, 14, 0)],
            'reviews.start': [datetime(2025, 6, 2, 9, 0), datetime(2025, 6, 3, 10, 0)],
            'reviews.lastChange': [datetime(2025, 6, 2, 9, 45), datetime(2025, 6, 4, 11, 0)],
            'precommits.start': [datetime(2025, 6, 3, 8, 0), datetime(2025, 6, 4, 13, 0)],
        }
        # Review 1: lastChange=09:45 > start=09:00 and > 60s => integration_start=09:45
        # Review 2: lastChange=11:00 => last_code_change=Jun4 11:00; 11:00 > 09:45 so start not updated
        # PCCs: Jun3 08:00 is not < Jun2 09:45; Jun4 13:00 is not < Jun2 09:45
        # Final: integration_start=Jun2 09:45, end=Jun5 14:00, no weekends => 76.25hrs
        self.assertEqual(integration_time(doc), 274_500_000)

    def test_simple_no_reviews(self):
        doc = {
            'changes.submitted': [datetime(2025, 6, 5, 14, 0)],
            'reviews.start': [],
            'reviews.lastChange': [],
            'precommits.start': [datetime(2025, 6, 4, 13, 0)],
        }
        # No reviews; pcc Jun4 13:00 < integration_end Jun5 14:00 => integration_start=Jun4 13:00 => 25hrs
        self.assertEqual(integration_time(doc), 90_000_000)


class TestUserDelay(unittest.TestCase):
    def test_sample(self):
        doc = {
            'changes.submitted': [datetime(2025, 6, 5, 15, 0)],
            'reviews.closed': [datetime(2025, 6, 3, 11, 0), datetime(2025, 6, 4, 17, 0)],
            'precommits.finish': [datetime(2025, 6, 2, 16, 0), datetime(2025, 6, 3, 14, 0)],
        }
        # user_start=2025-06-04 17:00, end=2025-06-05 15:00, no weekend => 22hrs
        self.assertEqual(user_delay(doc), 79_200_000)

    def test_returns_zero_when_no_reviews_or_pccs(self):
        doc = {
            'changes.submitted': [datetime(2025, 6, 5, 15, 0)],
            'reviews.closed': [],
            'precommits.finish': [],
        }
        self.assertEqual(user_delay(doc), 0)


class TestPrecommitTotalTime(unittest.TestCase):
    def test_sample(self):
        doc = {
            'changes.submitted': [datetime(2025, 6, 5, 15, 0)],
            'reviews.start': [datetime(2025, 6, 2, 9, 0), datetime(2025, 6, 3, 10, 0)],
            'reviews.lastChange': [datetime(2025, 6, 2, 10, 0), datetime(2025, 6, 4, 11, 0)],
            'precommits.start': [
                datetime(2025, 6, 3, 14, 0),
                datetime(2025, 6, 4, 12, 0),
                datetime(2025, 6, 5, 13, 0),
            ],
            'precommits.finish': [
                datetime(2025, 6, 3, 14, 30),
                datetime(2025, 6, 4, 13, 0),
                datetime(2025, 6, 5, 14, 0),
            ],
        }
        # 30min + 1hr + 1hr = 2.5hrs
        self.assertEqual(precommit_total_time(doc), 9_000_000)


class TestPccDelay(unittest.TestCase):
    def test_sample(self):
        doc = {
            'reviews.closed': [datetime(2025, 6, 12, 15, 30), datetime(2025, 6, 13, 11, 0)],
            'precommits.finish': [datetime(2025, 6, 16, 10, 0)],
        }
        # reviews_end=Jun13 11:00, pccs_end=Jun16 10:00, spans weekend (2 days)
        # adjusted pccs_end=Jun14 10:00 => 23hrs
        self.assertEqual(pcc_delay(doc), 82_800_000)

    def test_returns_zero_when_reviews_after_pccs(self):
        doc = {
            'reviews.closed': [datetime(2025, 6, 16, 10, 0)],
            'precommits.finish': [datetime(2025, 6, 13, 11, 0)],
        }
        self.assertEqual(pcc_delay(doc), 0)


class TestPrecommitMarkedSuccessManually(unittest.TestCase):
    def test_true(self):
        doc = {'precommits.markedSuccessManually': [False, True, False]}
        self.assertTrue(precommit_marked_success_manually(doc))

    def test_false(self):
        doc = {'precommits.markedSuccessManually': [False, False]}
        self.assertFalse(precommit_marked_success_manually(doc))

    def test_missing_key(self):
        self.assertFalse(precommit_marked_success_manually({}))


class TestPrecommitCount(unittest.TestCase):
    def test_sample(self):
        doc = {
            'changes.submitted': [datetime(2025, 6, 16, 10, 0)],
            'reviews.start': [datetime(2025, 6, 16, 8, 0)],
            'reviews.lastChange': [datetime(2025, 6, 16, 8, 5)],
            'precommits.start': [
                datetime(2025, 6, 16, 9, 0),
                datetime(2025, 6, 16, 10, 30),
                datetime(2025, 6, 16, 11, 0),
            ],
        }
        # integration_start=9:00; all 3 precommits qualify
        self.assertEqual(precommit_count(doc), 3)


class TestChangesCount(unittest.TestCase):
    def test_sample(self):
        doc = {'changes.submitted': [datetime(2025, 6, 5), datetime(2025, 6, 6)]}
        self.assertEqual(changes_count(doc), 2)


class TestReviewerCount(unittest.TestCase):
    def test_with_reviewers(self):
        doc = {'reviews.reviewer': ['alice', 'bob', 'charlie']}
        self.assertEqual(reviewer_count(doc), 3)

    def test_empty(self):
        doc = {'reviews.reviewer': []}
        self.assertEqual(reviewer_count(doc), 0)

    def test_missing_key(self):
        self.assertEqual(reviewer_count({}), 0)


class TestPccGrandTotal(unittest.TestCase):
    def test_sample(self):
        doc = {'precommits.id': ['pcc1', 'pcc2', 'pcc3']}
        self.assertEqual(pcc_grand_total(doc), 3)


if __name__ == '__main__':
    unittest.main()
