import unittest
from unittest.mock import patch

from autonomy.notifier import BatteryAlertMonitor


class TestNotifier(unittest.TestCase):
    def test_low_battery_alert_and_cooldown(self):
        mon = BatteryAlertMonitor(low_voltage=7.3, critical_voltage=7.0, cooldown_s=600.0)
        with patch("autonomy.notifier.send_webhook_notification", return_value=True) as mock_send:
            self.assertIsNone(mon.check(8.1, now=100.0))
            msg = mon.check(7.2, now=200.0)
            self.assertIsNotNone(msg)
            self.assertIn("7.20V", msg)
            self.assertEqual(mock_send.call_count, 1)
            # Within cooldown -> no spam
            self.assertIsNone(mon.check(7.1, now=300.0))
            # After cooldown -> alerts again
            msg2 = mon.check(6.9, now=900.0)
            self.assertIsNotNone(msg2)
            self.assertIn("紧急", msg2)
            self.assertEqual(mock_send.call_count, 2)


if __name__ == "__main__":
    unittest.main()
