import unittest

from inbox import inbox


class InboxTest(unittest.TestCase):
    def test_inbox(self):
        records = [{"email": "first", "active": True}, {"email": "other", "active": False}]
        self.assertEqual(inbox(records), ["first"])
