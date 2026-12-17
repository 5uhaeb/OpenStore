import hashlib, subprocess
import pytest
from repo2app.frameworks.api import plan
from repo2app.frameworks.runner import Worker, CommandResult, execute_plan
URL="https://github.com/example/test"
ORIGIN="https://example.org"

@pytest.fixture
def fixture(tmp_path):
    def git(*a):return subprocess.check_output(["git","-c","user.name=Test","-c","user.email=test@example.invalid",*a],cwd=tmp_path,text=True).strip()
    git("init","-q");git("remote","add","origin",URL)
    (tmp_path/"LICENSE").write_text("SPDX-License-Identifier: MIT")
    (tmp_path/"package.json").write_text('{"name":"fixture","scripts":{"start":"node server.js"}}')
    (tmp_path/"package-lock.json").write_text('{"lockfileVersion":3}')
    git("add",".");git("commit","-qm","fixture")
    return tmp_path,git("rev-parse","HEAD")

def test_fullstack_execution_requires_deployment_evidence(fixture):
    root,sha=fixture
    p=plan(root,"node-fullstack",origin=ORIGIN)
    assert p.status=="ready"
    worker=Worker(lambda *a:CommandResult(0),reviewed_commit=sha,credential_free=True)
    result=execute_plan(root,p,URL,sha,"MIT",worker)
    assert result["status"]=="compiled-fullstack-unhosted" and not result["deployment_verified"]
    result=execute_plan(root,p,URL,sha,"MIT",worker,deployment_probe=lambda *a:{"origin":ORIGIN,"commit":"0"*40,"https_verified":True,"backend_roundtrip":True,"evidence_id":"test"})
    assert result["status"]=="deployment-unverified"
    evidence={"origin":ORIGIN,"commit":sha,"https_verified":True,"backend_roundtrip":True,"evidence_id":"fixture-only"}
    result=execute_plan(root,p,URL,sha,"MIT",worker,deployment_probe=lambda *a:evidence)
    assert result["status"]=="hosted-unpackaged" and not result["runtime_verified"]

def test_hosted_package_flow(fixture,tmp_path):
    root,sha=fixture
    p=plan(root,"node-fullstack",origin=ORIGIN)
    w=Worker(lambda *a:CommandResult(0),reviewed_commit=sha,credential_free=True)
    evidence={"origin":ORIGIN,"commit":sha,"https_verified":True,"backend_roundtrip":True,"evidence_id":"fixture-only"}
    def package(origin,review):
        assert origin==ORIGIN and review.commit==sha
        apk=tmp_path/"result.apk";apk.write_bytes(b"unit fixture");return apk
    def inspect(apk):return {"structurally_valid":True,"signature":{"verifies":True},"launchable_activity":"fixture.Main","sha256":hashlib.sha256(apk.read_bytes()).hexdigest()}
    result=execute_plan(root,p,URL,sha,"MIT",w,hosted_packager=package,deployment_probe=lambda *a:evidence,apk_inspector=inspect)
    assert result["status"]=="verified-apk-runtime-unverified"
    assert result["deployment_verified"] and not result["runtime_verified"]

def test_explicit_origin_required(tmp_path):
    assert plan(tmp_path,"node-fullstack").status=="blocked"
