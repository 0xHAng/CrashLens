import unittest
from runner import action, crash_for, locate


class AndroidTest(unittest.TestCase):
    def test_other_app(self):
        log = "FATAL EXCEPTION: main\nProcess: org.demo.extra, PID: 9\nException"
        self.assertEqual(crash_for(log, "org.demo"), "")

    def test_secondary_process(self):
        log = "FATAL EXCEPTION: main\nProcess: org.demo:remote, PID: 9\nException"
        self.assertEqual(crash_for(log, "org.demo"), log)

    def test_native(self):
        log = "*** *** *** ***\npid: 42 >>> org.demo <<<\nsignal 6"
        self.assertEqual(crash_for(log, "org.demo"), log)

    def test_control(self):
        xml = '<hierarchy><node text="OK" package="org.demo" bounds="[4,6][8,10]"/></hierarchy>'
        self.assertEqual(locate(xml, "org.demo", "ok"), (6, 8))
        with self.assertRaises(ValueError):
            locate(xml, "org.other", "OK")

    def test_action(self):
        self.assertEqual(action({"swipe":"up"}), ("swipe", "up"))
        with self.assertRaises(ValueError):
            action({"text":"a; b"})


if __name__ == "__main__":
    unittest.main()
