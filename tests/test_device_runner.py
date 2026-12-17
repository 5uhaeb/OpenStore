import subprocess,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from repo2app.apk_inspect import sha256_file
from repo2app.device_test import run_smoke,wait_for_ready

class DeviceRunnerTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.apk=Path(t.name)/"a.apk";self.apk.write_bytes(b"fixture")
        self.info={"sha256":sha256_file(self.apk),"structurally_valid":True,"package":"acme.app","launchable_activity":"acme.app.Main"}
        self.calls=[]
        self.now=0
    def clock(self):
        return self.now
    def sleep(self,seconds):
        self.now+=seconds
    def runner(self,args,**kw):
        self.calls.append(args)
        outputs={"get-state":"device","shell getprop sys.boot_completed":"1",
                 "shell pm list packages android":"package:android\npackage:com.android.shell",
                 "shell service check activity":"Service activity: found",
                 "shell pm list packages acme.app":"","install":"Success",
                 "shell am start -W -n acme.app/acme.app.Main":"Status: ok",
                 "shell pidof acme.app":"1234","uninstall":"Success"}
        key=" ".join(args[3:])
        if args[3] in {"install","uninstall"}:key=args[3]
        return SimpleNamespace(returncode=0,stdout=outputs[key],stderr="")
    def smoke(self,runner=None,authorized=True,timeout=20):
        return run_smoke("emulator-5554",self.apk,self.info,authorized,runner or self.runner,
                         boot_timeout=timeout,boot_poll_interval=1,clock=self.clock,sleep=self.sleep)
    def test_run(self):
        r=self.smoke()
        self.assertTrue(all(r[k] for k in ("install","launch","process","cleanup")))
        self.assertTrue(r["readiness"]["ready"])
        self.assertEqual(r["readiness"]["consecutive_passes"],2)
        self.assertEqual(r["functional_smoke_test"],"not-tested")
    def test_requires_authorization(self):
        with self.assertRaises(ValueError):self.smoke(authorized=False)
        self.assertEqual(self.calls,[])
    def test_existing_package_refused(self):
        def run(args,**kw):
            if args[3:]==["shell","pm","list","packages","acme.app"]:
                return SimpleNamespace(returncode=0,stdout="package:acme.app\n",stderr="")
            return self.runner(args,**kw)
        with self.assertRaises(ValueError):self.smoke(run)
    def test_tampered_refused(self):
        self.apk.write_bytes(b"modified")
        with self.assertRaises(ValueError):self.smoke()
    def test_online_but_boot_incomplete_never_installs(self):
        def run(args,**kw):
            if args[3:]==["shell","getprop","sys.boot_completed"]:
                return SimpleNamespace(returncode=0,stdout="",stderr="")
            return self.runner(args,**kw)
        r=self.smoke(run)
        self.assertFalse(r["readiness"]["ready"])
        self.assertEqual(r["readiness"]["reason"],"Android boot incomplete")
        self.assertFalse(r["install"])
        self.assertFalse(any(a[3]=="install" for a in self.calls))
    def test_boot_complete_but_package_manager_not_responsive(self):
        def run(args,**kw):
            if args[3:]==["shell","pm","list","packages","android"]:
                raise subprocess.TimeoutExpired(args,kw["timeout"])
            return self.runner(args,**kw)
        r=self.smoke(run)
        self.assertFalse(r["readiness"]["ready"])
        self.assertIn("package manager",r["readiness"]["reason"])
        self.assertFalse(any(a[3]=="install" for a in self.calls))
    def test_transient_failure_recovers_and_two_passes_required(self):
        checks=[]
        def run(args,**kw):
            if args[3:]==["shell","service","check","activity"]:
                checks.append(self.now)
                if len(checks)==2:
                    return SimpleNamespace(returncode=0,stdout="Service activity: not found",stderr="")
            return self.runner(args,**kw)
        self.assertTrue(self.smoke(run)["install"])
        self.assertEqual(len(checks),4)
    def test_boot_timeout_is_bounded(self):
        def run(args,**kw):
            self.assertGreater(kw["timeout"],0)
            self.assertLessEqual(kw["timeout"],3-self.now)
            return SimpleNamespace(returncode=1,stdout="",stderr="")
        r=wait_for_ready("emulator-5554",run,timeout=3,poll_interval=2,clock=self.clock,sleep=self.sleep)
        self.assertFalse(r["ready"])
        self.assertEqual(self.now,3)
    def test_non_launchable_never_claims_functional_pass(self):
        def run(args,**kw):
            if args[3:6]==["shell","am","start"]:
                return SimpleNamespace(returncode=0,stdout="Error: Activity not started",stderr="")
            return self.runner(args,**kw)
        r=self.smoke(run)
        self.assertTrue(r["install"])
        self.assertTrue(r["cleanup"])
        self.assertFalse(r["launch"])
        self.assertFalse(r["process"])
        self.assertEqual(r["functional_smoke_test"],"not-tested")
