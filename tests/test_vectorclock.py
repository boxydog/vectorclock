import unittest
from typing import cast

from vectorclock.vectorclock import VectorClock


class TestVectorClock(unittest.TestCase):
    def test_compare(self):
        vca1 = VectorClock({"A": 1})
        # self-comparison
        self.assertEqual(vca1, vca1)
        self.assertEqual(0, vca1.compare(vca1, True))
        self.assertFalse(vca1 > vca1)
        # self.assertTrue(vca1 >= vca1)
        self.assertFalse(vca1 < vca1)
        # self.assertTrue(vca1 <= vca1)

        # A clock is never equal to something that is not a clock
        self.assertNotEqual(vca1, None)
        self.assertNotEqual(vca1, "x")
        self.assertIn(vca1, [None, vca1])
        # but ordering against something that is not a clock is an error
        with self.assertRaises(TypeError):
            _ = vca1 < None
        with self.assertRaises(TypeError):
            _ = vca1 > None

        # Compare to greater clock
        vca2 = VectorClock({"A": 2})
        self.assertNotEqual(vca1, vca2)
        self.assertLess(vca1, vca2)
        # self.assertLessEqual(vca1, vca2)
        self.assertGreater(vca2, vca1)
        # self.assertGreaterEqual(vca2, vca1)

        # different processes with tied max clock
        # these are unordered but, we tie-break deterministically by default
        vcb = VectorClock({"B": 1})
        self.assertFalse(vca1 == vcb)
        self.assertFalse(vca1 > vcb)
        # self.assertFalse(vca1 >= vcb)
        self.assertTrue(vca1 != vcb)
        self.assertFalse(vca1 < vcb)
        # self.assertTrue(vca1 <= vcb)

        # If we tie-break (default), these are ordered, and compare returns -1
        self.assertEqual(-1, vca1.compare(vcb, True))
        # If we don't tie-break, these are unordered, and compare returns 0
        self.assertEqual(0, vca1.compare(vcb, False))

        # different processes with different max clock
        # tiebreaking picks the higher max
        vcb2 = VectorClock({"B": 2})
        self.assertFalse(vca1 == vcb2)
        self.assertTrue(vca1 != vcb2)
        self.assertFalse(vca1 < vcb2)
        # self.assertTrue(vca1 <= vcb2)
        self.assertFalse(vca1 > vcb2)
        # self.assertFalse(vca1 >= vcb2)
        self.assertEqual(-1, vca1.compare(vcb2, True))

    def test_compare_add_element(self):
        # adding an element makes rev go up
        vcc = VectorClock({"client": 44})
        vcs = VectorClock({"client": 44, "server": 38})
        self.assertEqual(-1, vcc.compare(vcs, True))

        # TODO: random cases testing that adding an element makes rev go up

    def test_compare_unordered(self):
        """These elements are unordered."""
        vc1 = VectorClock({"client": 1, "server": 2})
        vc2 = VectorClock({"client": 2, "server": 1})
        self.assertEqual(0, vc1.compare(vc2, False))
        self.assertEqual(-1, vc1.compare(vc2, True))

    def test_compare_tiebreak_returns_sign(self):
        """Tiebreaking on max clock returns -1 or 1, however far apart."""
        vc1 = VectorClock({"client": 1, "server": 2})
        vc2 = VectorClock({"client": 9, "server": 1})
        self.assertEqual(-1, vc1.compare(vc2, True))
        self.assertEqual(1, vc2.compare(vc1, True))

    def test_counts_at_least_one(self):
        for bad in (0, -1):
            with self.assertRaises(ValueError):
                VectorClock({"A": bad})
            with self.assertRaises(ValueError):
                VectorClock({}).with_clock("A", bad)
        for bad in ("1", 1.5, True):
            with self.assertRaises(TypeError):
                VectorClock(cast("dict", {"A": bad}))
        with self.assertRaises(ValueError):
            VectorClock.from_string('{"A":0}')

    def test_with_clock_get_clock(self):
        vca0 = VectorClock({})
        vca1 = vca0.with_clock("A", 1)
        self.assertEqual(1, vca1.get_clock("A"))
        self.assertIsNone(vca1.get_clock("nope"))
        # the original is unchanged
        self.assertIsNone(vca0.get_clock("A"))
        self.assertEqual(vca1, VectorClock({}).with_clock("A", 1))

        # can go forwards
        self.assertEqual(2, vca1.with_clock("A", 2).get_clock("A"))
        # can't go backwards
        with self.assertRaises(ValueError):
            vca1.with_clock("A", 2).with_clock("A", 1)

    def test_immutable(self):
        counts = {"A": 1}
        vc = VectorClock(counts)
        counts["A"] = 2
        self.assertEqual(1, vc.get_clock("A"))
        with self.assertRaises(TypeError):
            cast("dict", vc.clocks)["A"] = 2

    def test_hashable(self):
        vc1 = VectorClock({"A": 1, "B": 2})
        vc1_again = VectorClock.from_string('{"B":2,"A":1}')
        self.assertEqual(hash(vc1), hash(vc1_again))
        self.assertEqual({vc1}, {vc1, vc1_again})
        self.assertEqual("doc", {vc1: "doc"}[vc1_again])
        self.assertNotIn(VectorClock({"A": 2, "B": 2}), {vc1})

    def test_empty_vectorclock(self):
        # empty is < any set clock
        ve = VectorClock({})
        self.assertEqual("{}", str(ve))

        va = VectorClock({"A": 1})
        self.assertFalse(ve == va)
        self.assertTrue(ve != va)
        self.assertTrue(ve < va)
        # self.assertTrue(ve <= va)
        self.assertFalse(ve > va)
        # self.assertFalse(ve >= va)

    def test_str(self):
        vc = VectorClock({"A": 1, "B": 3, "a": 10})
        str_rep = '{"A":1,"B":3,"a":10}'
        # to string
        self.assertEqual(str_rep, str(vc))

        # from string
        self.assertEqual(vc, VectorClock.from_string(str_rep))

        # from empty string
        self.assertEqual(VectorClock({}), VectorClock.from_string("{}"))
