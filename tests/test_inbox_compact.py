import os, sys, tempfile, time, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import server  # noqa: E402

BLOCK = "#SMS#\nDate: 30 Dec 2026\nSender: TEST\nFake bank alert {n}: debited INR {n}.00\n"


class CompactTests(unittest.TestCase):
    def write(self, text, age=60):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "bank-sms.txt")
        open(p, "w").write(text)
        t = time.time() - age
        os.utime(p, (t, t))
        return p

    def test_duplicates_are_dropped_and_order_kept(self):
        p = self.write((BLOCK.format(n=1) + BLOCK.format(n=2)) * 50)
        before, after = server.compact_inbox(p, min_bytes=100)
        self.assertLess(after, before)
        out = open(p).read()
        self.assertEqual(out.count("#SMS#"), 2)
        self.assertLess(out.index("alert 1"), out.index("alert 2"))

    def test_small_file_is_left_alone(self):
        p = self.write(BLOCK.format(n=1) * 3)
        before, after = server.compact_inbox(p)  # default threshold
        self.assertEqual(before, after)
        self.assertEqual(open(p).read().count("#SMS#"), 3)

    def test_file_being_written_is_left_alone(self):
        p = self.write(BLOCK.format(n=1) * 50, age=0)
        before, after = server.compact_inbox(p, min_bytes=100)
        self.assertEqual(before, after)

    def test_every_distinct_message_survives(self):
        p = self.write("".join(BLOCK.format(n=i) for i in range(30)) * 3)
        server.compact_inbox(p, min_bytes=100)
        out = open(p).read()
        for i in range(30):
            self.assertIn(f"alert {i}:", out)


if __name__ == "__main__":
    unittest.main()
