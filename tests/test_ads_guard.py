from __future__ import annotations

import unittest
from pathlib import Path

from tools.ads import guard
from tools.ads.changes import Change

BUDGETS = {'App GC PL': {'daily_budget_usd': 5.0, 'target_cpa_usd': 1.5, 'approved': '2026-12-05 owner via hub'}}


def _change(*operations) -> Change:
    return Change(id='t', root=Path('.'), operations=list(operations))


def _create(budget=5.0, tcpa=1.5) -> dict:
    return {'type': 'create_campaign', 'name': 'App GC PL', 'daily_budget_usd': budget, 'target_cpa_usd': tcpa}


class GuardTest(unittest.TestCase):
    def test_set_budget_without_entry_should_be_refused(self):
        refusals = guard.check(_change({'type': 'set_budget', 'campaign': 'Other', 'daily_budget_usd': 5}), BUDGETS)
        self.assertEqual(len(refusals), 1)
        self.assertIn('Other', refusals[0])

    def test_set_budget_with_other_value_should_be_refused(self):
        refusals = guard.check(_change({'type': 'set_budget', 'campaign': 'App GC PL', 'daily_budget_usd': 6.0}),
                               BUDGETS)
        self.assertEqual(len(refusals), 1)

    def test_empty_approved_should_be_refused(self):
        budgets = {'App GC PL': dict(BUDGETS['App GC PL'], approved='')}
        self.assertEqual(len(guard.check(_change(_create()), budgets)), 1)

    def test_create_campaign_with_mismatched_tcpa_should_be_refused(self):
        refusals = guard.check(_change(_create(tcpa=2.0)), BUDGETS)
        self.assertEqual(len(refusals), 1)
        self.assertIn('target_cpa_usd', refusals[0])

    def test_matching_values_should_pass(self):
        ops = [_create(), {'type': 'set_target', 'campaign': 'App GC PL', 'target_cpa_usd': 1.50000001}]
        self.assertEqual(guard.check(_change(*ops), BUDGETS), [])

    def test_value_rounding_to_approved_cents_should_still_be_refused(self):
        refusals = guard.check(_change({'type': 'set_target', 'campaign': 'App GC PL', 'target_cpa_usd': 1.5049}),
                               BUDGETS)
        self.assertEqual(len(refusals), 1)

    def test_non_numeric_money_should_be_refused_not_crash(self):
        refusals = guard.check(_change({'type': 'set_budget', 'campaign': 'App GC PL', 'daily_budget_usd': '5usd'}),
                               BUDGETS)
        self.assertEqual(len(refusals), 1)

    def test_pause_enable_remove_and_assets_should_pass_without_budgets(self):
        ops = [{'type': t, 'campaign': 'Unknown'} for t in ('pause', 'enable', 'remove_campaign', 'add_assets',
                                                            'remove_assets', 'set_geo', 'set_languages')]
        self.assertEqual(guard.check(_change(*ops), {}), [])


if __name__ == '__main__':
    unittest.main()
