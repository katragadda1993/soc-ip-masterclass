import unittest
from reference_design.model import Die, MultiDieSoC, Op, ProtocolError

class ModelTests(unittest.TestCase):
    def setUp(self):
        self.soc = MultiDieSoC(credits=2)
        self.addr = self.soc.HBM_BASE + 0x100

    def test_shared_read_downgrades_owner(self):
        self.soc.write(Die.C0, self.addr, b"AB")
        self.assertEqual(self.soc.read(Die.C1, self.addr), b"A")
        state = self.soc.directory.state(self.addr)
        self.assertIsNone(state.owner)
        self.assertEqual(state.sharers, {Die.C0, Die.C1})

    def test_exclusive_write_invalidates_sharers(self):
        self.soc.read(Die.C0, self.addr)
        self.soc.read(Die.C1, self.addr)
        self.assertEqual(self.soc.write(Die.C1, self.addr, b"Z"), (Die.C0,))
        self.assertEqual(self.soc.read(Die.C0, self.addr), b"Z")

    def test_credit_backpressure_and_return(self):
        a = self.soc.begin(Die.C0, self.addr, Op.READ)
        b = self.soc.begin(Die.C0, self.addr + 1, Op.READ)
        with self.assertRaisesRegex(ProtocolError, "backpressure"):
            self.soc.begin(Die.C0, self.addr + 2, Op.READ)
        self.soc.finish(a)
        self.soc.finish(b)
        self.assertEqual(self.soc.links[Die.C0].available, 2)

    def test_reset_rejects_late_completion(self):
        t = self.soc.begin(Die.C0, self.addr, Op.WRITE, b"X")
        self.soc.reset_die(Die.C0)
        with self.assertRaisesRegex(ProtocolError, "stale"):
            self.soc.finish(t)
        self.assertEqual(self.soc.read(Die.C1, self.addr), b"\\x00")

    def test_bad_address_and_line_crossing(self):
        with self.assertRaisesRegex(ProtocolError, "aperture"):
            self.soc.read(Die.C0, 0x40000000)
        with self.assertRaisesRegex(ProtocolError, "line"):
            self.soc.write(Die.C0, self.addr + 63, b"XY")

if __name__ == "__main__":
    unittest.main(verbosity=2)
