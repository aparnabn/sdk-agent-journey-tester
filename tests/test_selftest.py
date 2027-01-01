"""Runs the full journey and the tool loop against the local self-test adapter (no network)."""
import os
import unittest

os.environ["QA_ALLOW_LOCAL_EXEC"] = "true"

from sdk_journey.adapters.local_selftest import LocalSelfTestAdapter
from sdk_journey.config import Settings
from sdk_journey.journey import Runner
from sdk_journey.redact import Redactor
from sdk_journey.tool_agent import ToolAgent

SETTINGS = Settings("local", "t", None, None, 60, "")


class JourneyTests(unittest.TestCase):
    def test_full_journey(self):
        runner = Runner(LocalSelfTestAdapter(), SETTINGS)
        j = runner.run()
        runner.cleanup()
        failed = [s for s in j.steps if s.status == "FAIL"]
        self.assertEqual(failed, [], failed)
        self.assertEqual(runner.created, [])

    def test_tool_loop(self):
        runner = Runner(LocalSelfTestAdapter(), SETTINGS)
        ToolAgent(runner).plan()
        runner.cleanup()
        self.assertTrue(all(s.status == "PASS" for s in runner.j.steps), runner.j.steps)

    def test_redact(self):
        r = Redactor()
        r.add_secret("abcd-secret-9999")
        self.assertNotIn("abcd-secret-9999", r("x abcd-secret-9999"))


if __name__ == "__main__":
    unittest.main()
