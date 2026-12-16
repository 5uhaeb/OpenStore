import tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from repo2app.apk_inspect import sha256_file
from repo2app.device_test import run_smoke
class DeviceRunnerTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.apk=Path(t.name)/"a.apk";self.apk.write_bytes(b"fixture")
        self.info={"sha256":sha256_file(self.apk),"structurally_valid":True,"package":"acme.app","launchable_activity":"acme.app.Main"}
        self.calls=[]
    def runner(self,args,**kw):
        self.calls.append(args)
        outputs={"get-state":"device","shell pm list packages acme.app":"","install":"Success","shell am start -W -n acme.app/acme.app.Main":"Status: ok","shell pidof acme.app":"1234","uninstall":"Success"}
        key=" ".join(args[3:])
        if args[3] in {"install","uninstall"}:key=args[3]
        return SimpleNamespace(returncode=0,stdout=outputs[key],stderr="")
    def test_run(self):
        r=run_smoke("emulator-5554",self.apk,self.info,True,self.runner)
        self.assertTrue(all(r[k] for k in ("install","launch","process","cleanup")))
        self.assertEqual(r["functional_smoke_test"],"not-tested")
    def test_requires_authorization(self):
        with self.assertRaises(ValueError):run_smoke("emulator-5554",self.apk,self.info,False,self.runner)
        self.assertEqual(self.calls,[])
    def test_existing_package_refused(self):
        def run(args,**kw):
            if args[3]=="shell":return SimpleNamespace(returncode=0,stdout="package:acme.app\n",stderr="")
            return self.runner(args,**kw)
        with self.assertRaises(ValueError):run_smoke("emulator-5554",self.apk,self.info,True,run)
    def test_tampered_refused(self):
        self.apk.write_bytes(b"modified")
        with self.assertRaises(ValueError):run_smoke("emulator-5554",self.apk,self.info,True,self.runner)
