import unittest
from types import SimpleNamespace

from server import get_api_key_from_request


class ApiKeyHeaderTests(unittest.TestCase):
    def test_extracts_api_key_case_insensitively(self):
        request = SimpleNamespace(headers={"X-ApiKey": "abc123"})
        self.assertEqual(get_api_key_from_request(request), "abc123")


if __name__ == "__main__":
    unittest.main()
