import unittest

from draft_solver import DraftRequest, solve_draft


class DraftTests(unittest.TestCase):
    def solve(self, availability, maximum=2400, minimum=1800):
        request = DraftRequest(
            shifts=[(480, 840), (1320, 1980)], required=[1, 1],
            periods=[[(d*1440+a, d*1440+b) for a, b in [(480, 840), (1320, 1980)]]
                     for d in range(7)],
            employees=[dict(id="worker", minimum=min(maximum, minimum), maximum=maximum,
                            availability=availability)])
        return solve_draft(request)["schedule"]

    def test_unavailable_and_soft_minimum(self):
        grid = [["UNAVAILABLE", "UNAVAILABLE"] for _ in range(7)]
        self.assertFalse(any(day["shifts"] for day in self.solve(grid)))
        grid[2][0] = "AVAILABLE"
        self.assertEqual([len(d["shifts"]) for d in self.solve(grid)], [0, 0, 1, 0, 0, 0, 0])
        self.assertFalse(any(day["shifts"] for day in self.solve(grid, 359)))

    def test_overnight_overlap(self):
        grid = [["UNAVAILABLE", "UNAVAILABLE"] for _ in range(7)]
        grid[0][1] = grid[1][0] = "AVAILABLE"
        self.assertEqual(sum(len(day["shifts"]) for day in self.solve(grid)), 1)

    def test_single_shift_and_preference(self):
        grid = [["UNAVAILABLE", "UNAVAILABLE"] for _ in range(7)]
        grid[0] = ["PREFERRED", "AVAILABLE"]
        shifts = self.solve(grid, minimum=0)[0]["shifts"]
        self.assertEqual(len(shifts), 1)
        self.assertEqual(shifts[0]["shift"], (480, 840))
