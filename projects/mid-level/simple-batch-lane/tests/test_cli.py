import unittest

from domain.exceptions import ValidationError
from interfaces.cli.records import choose
from interfaces.cli.tables import grid


class CliTest(unittest.TestCase):
    def test_choose_refuses_an_empty_list(self):
        with self.assertRaises(ValidationError):
            choose("Client", [], lambda row: "x")

    def test_grid_keeps_the_requested_columns(self):
        view = grid("Clients", [{"id": 1, "status": "valid"}], ("id", "status"))
        self.assertEqual([column.header for column in view.columns], ["id", "status"])


if __name__ == "__main__":
    unittest.main()
