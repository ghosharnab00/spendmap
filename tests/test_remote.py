import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import server  # noqa: E402

LOCAL = {"127.0.0.1:8765", "localhost:8765"}
TS = "my-mac.tail1234.ts.net"


class HostTests(unittest.TestCase):
    def test_local_names_are_local(self):
        self.assertEqual(server.host_kind("127.0.0.1:8765", LOCAL, TS), "local")
        self.assertEqual(server.host_kind("localhost:8765", LOCAL, TS), "local")

    def test_own_tailscale_name_is_remote_with_or_without_port(self):
        self.assertEqual(server.host_kind(TS, LOCAL, TS), "remote")
        self.assertEqual(server.host_kind(TS + ":443", LOCAL, TS), "remote")
        self.assertEqual(server.host_kind("MY-MAC.tail1234.ts.net", LOCAL, TS), "remote")

    def test_everything_else_is_refused(self):
        for h in ("evil.example.com", "other.tail9999.ts.net", "127.0.0.1:9999", "", None, TS + ".evil.com"):
            self.assertIsNone(server.host_kind(h, LOCAL, TS), h)

    def test_no_tailscale_means_no_remote(self):
        self.assertIsNone(server.host_kind(TS, LOCAL, ""))


if __name__ == "__main__":
    unittest.main()
