import tempfile
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from repo2app.jobs import JobStore, JobConflict

class JobTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.now=100
        self.path=Path(self.tmp.name)/"jobs.db"
        self.store=JobStore(self.path,lambda:self.now)
    def submit(self,n=3):
        return self.store.submit("https://github.com/acme/app","a"*40,"android-gradle",n)
    def test_restart_and_finish(self):
        j=self.submit()
        s=JobStore(self.path,lambda:self.now)
        c=s.claim("worker")
        s.finish(j,c["token"],{"sha256":"b"*64})
        self.assertEqual(s.get(j)["state"],"built")
    def test_expiry_fencing(self):
        j=self.submit()
        a=self.store.claim("a",5)
        self.now+=6
        b=self.store.claim("b")
        self.assertEqual(b["attempts"],2)
        with self.assertRaises(JobConflict):
            self.store.finish(j,a["token"],{"sha256":"b"*64})
        self.store.finish(j,b["token"],{"sha256":"c"*64})
    def test_cancel_revokes(self):
        j=self.submit()
        a=self.store.claim("a")
        self.assertTrue(self.store.cancel(j))
        with self.assertRaises(JobConflict):
            self.store.heartbeat(j,a["token"])
        self.assertEqual(self.store.get(j)["state"],"cancelled")
    def test_retry_limit(self):
        j=self.submit(2)
        for _ in range(2):
            a=self.store.claim("a")
            self.store.fail(j,a["token"],"fixture",True)
        self.assertEqual(self.store.get(j)["state"],"failed")
        self.assertIsNone(self.store.claim("a"))
    def test_concurrent_claim(self):
        self.submit()
        with ThreadPoolExecutor(max_workers=4) as pool:
            results=list(pool.map(lambda i:self.store.claim(str(i)),range(4)))
        self.assertEqual(sum(x is not None for x in results),1)
    def test_expiry_exhaustion(self):
        j=self.submit(1)
        self.store.claim("a",1)
        self.now+=2
        self.assertIsNone(self.store.claim("b"))
        self.assertEqual(self.store.get(j)["state"],"failed")
