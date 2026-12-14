import unittest

from gen.routes import ROUTES, match


class RouteTests(unittest.TestCase):
    def test_static(self):
        self.assertEqual(match("GET", "/users"), ("list_users", {}))
        self.assertEqual(match("POST", "/users"), ("create_user", {}))
        self.assertEqual(match("GET", "/health"), ("health", {}))

    def test_param(self):
        self.assertEqual(match("GET", "/users/42"), ("get_user", {"id": "42"}))
        self.assertEqual(match("DELETE", "/users/7"), ("delete_user", {"id": "7"}))

    def test_no_match(self):
        self.assertIsNone(match("GET", "/nope"))
        self.assertIsNone(match("PUT", "/users"))

    def test_route_count(self):
        self.assertEqual(len(ROUTES), 5)


if __name__ == "__main__":
    unittest.main()
