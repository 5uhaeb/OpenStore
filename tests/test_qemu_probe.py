import gzip
import tempfile
import unittest
from pathlib import Path
from repo2app.qemu_probe import initramfs,probe_command,run_probe

class QemuProbeTests(unittest.TestCase):
    def test_deterministic_initramfs(self):
        a=initramfs(b"fixture")
        self.assertEqual(a,initramfs(b"fixture"))
        self.assertIn(b"OPENSTORE_GUEST_EXEC_OK",gzip.decompress(a))
    def test_no_network_or_mount(self):
        cmd=probe_command("/kernel","/initrd")
        self.assertEqual(cmd[cmd.index("-accel")+1],"tcg")
        self.assertEqual(cmd[cmd.index("-nic")+1],"none")
        self.assertNotIn("-virtfs",cmd)
        self.assertNotIn("-enable-kvm",cmd)
    def test_digest_gate(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"input";p.write_bytes(b"fixture")
            with self.assertRaises(ValueError):
                run_probe(p,p,"a"*64,"b"*64)
