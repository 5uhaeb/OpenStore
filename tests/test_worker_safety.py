import unittest,sys,tempfile
from pathlib import Path
from repo2app.worker import run_bounded,docker_command
from repo2app.core import build_plan,RepoError
RECORD={"repository":"acme/app","commit":"a"*40,"license":"MIT","redistribution_precheck":True,"android":{"kind":"gradle-android","gradle_wrapper":True,"modules":["app"]}}
class WorkerTests(unittest.TestCase):
    def test_unsafe_module_rejected(self):
        r={**RECORD,"android":{**RECORD["android"],"modules":["app;echo bad"]}}
        with self.assertRaises(RepoError):build_plan(r)
    def test_arguments_not_interpolated(self):
        p=build_plan(RECORD)
        a=docker_command(p,"openstore:local",Path("/tmp/test"),"fixture")
        self.assertEqual(a[-4:],["acme/app","a"*40,":app:assembleDebug","app"])
        self.assertIn("--read-only",a)
    def test_invalid_image(self):
        with self.assertRaises(RepoError):docker_command(build_plan(RECORD),"--privileged","/tmp/test","fixture")
    def test_log_tail(self):
        code,log,reason=run_bounded([sys.executable,"-c","print('x'*1000000);print('end')"],10)
        self.assertEqual(code,0);self.assertIsNone(reason);self.assertLessEqual(len(log),5000);self.assertTrue(log.endswith("end\n"))
    def test_cancel_subprocess(self):
        code,log,reason=run_bounded([sys.executable,"-c","import time;time.sleep(10)"],15,lambda:True)
        self.assertEqual(reason,"cancelled")
    def test_timeout_subprocess(self):
        code,log,reason=run_bounded([sys.executable,"-c","import time;time.sleep(10)"],.1)
        self.assertEqual(reason,"timed-out")
