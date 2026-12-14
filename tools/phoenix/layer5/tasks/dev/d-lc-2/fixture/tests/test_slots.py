import unittest

from schedkit import free_slots


class SlotTests(unittest.TestCase):
    def test_no_busy(self):
        self.assertEqual(free_slots([]), [(480, 1020)])

    def test_middle(self):
        self.assertEqual(free_slots([(500, 600)]), [(480, 500), (600, 1020)])

    def test_busy_at_day_start(self):
        self.assertEqual(free_slots([(480, 540)]), [(540, 1020)])

    def test_busy_until_day_end(self):
        self.assertEqual(free_slots([(900, 1020)]), [(480, 900)])

    def test_overlapping_busy(self):
        self.assertEqual(free_slots([(500, 600), (550, 700)]), [(480, 500), (700, 1020)])

    def test_busy_outside_day(self):
        self.assertEqual(free_slots([(100, 200), (1100, 1200)]), [(480, 1020)])


if __name__ == "__main__":
    unittest.main()
