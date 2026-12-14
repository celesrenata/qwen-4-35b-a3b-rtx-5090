import unittest

from gen.models import Order, Point, User


class ModelTests(unittest.TestCase):
    def test_point(self):
        p = Point(1, 2)
        self.assertEqual((p.x, p.y), (1, 2))
        self.assertEqual(Point.FIELDS, ("x", "y"))

    def test_user(self):
        self.assertEqual(User(7, "a@b.c").email, "a@b.c")

    def test_order(self):
        o = Order(1, 7, 999)
        self.assertEqual((o.id, o.user_id, o.total), (1, 7, 999))
        self.assertEqual(Order.FIELDS, ("id", "user_id", "total"))


if __name__ == "__main__":
    unittest.main()
