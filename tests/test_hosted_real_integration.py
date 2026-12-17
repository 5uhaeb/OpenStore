"""Real Node + locked install + local TLS round trip; no remote deployment/device."""
import json, os, shutil, subprocess, time
from pathlib import Path
import pytest
from repo2app.frameworks.api import plan
from repo2app.frameworks.runner import Worker, CommandResult, execute_plan

@pytest.mark.skipif(not all(shutil.which(x) for x in ("node","npm","openssl","curl","git")),reason="Requires local Node and TLS tools")
def test_real_fullstack_roundtrip(tmp_path):
    root=tmp_path/"repo";root.mkdir()
    runtime=tmp_path/"runtime";runtime.mkdir()
    origin="https://fixture.test";url="https://github.com/example/fullstack-fixture"
    env={**os.environ,"npm_config_audit":"false","npm_config_fund":"false"}
    (root/"LICENSE").write_text("SPDX-License-Identifier: MIT")
    (root/".gitignore").write_text("node_modules/\ndist/\n")
    (root/"package.json").write_text(json.dumps({"name":"fixture","version":"1.0.0","private":True,"scripts":{"build":"node build.js","start":"node server.js"}}))
    (root/"package-lock.json").write_text(json.dumps({"name":"fixture","version":"1.0.0","lockfileVersion":3,"requires":True,"packages":{"":{"name":"fixture","version":"1.0.0"}}}))
    (root/"build.js").write_text("const fs=require('fs');fs.mkdirSync('dist');fs.writeFileSync('dist/index.html','<!doctype html><h1>fixture app</h1>');")
    (root/"server.js").write_text("""const https=require('https'),fs=require('fs');
const server=https.createServer({key:fs.readFileSync(process.env.FIXTURE_KEY),cert:fs.readFileSync(process.env.FIXTURE_CERT)},(req,res)=>{
if(req.method==='GET'&&req.url==='/'){res.setHeader('Content-Type','text/html');return res.end(fs.readFileSync('dist/index.html'));}
if(req.method==='POST'&&req.url==='/api/echo'){let raw='';req.on('data',b=>{raw+=b;if(raw.length>128)req.destroy()});req.on('end',()=>{try{const j=JSON.parse(raw);res.setHeader('Content-Type','application/json');res.end(JSON.stringify({value:j.value,commit:process.env.FIXTURE_COMMIT}));}catch{res.writeHead(400);res.end()}});return;}
res.writeHead(404);res.end();});
server.listen(0,'127.0.0.1',()=>fs.writeFileSync(process.env.FIXTURE_PORT,String(server.address().port)));""")
    def git(*a):return subprocess.check_output(["git","-c","user.name=Test","-c","user.email=test@example.invalid",*a],cwd=root,text=True).strip()
    git("init","-q");git("remote","add","origin",url);git("add",".");git("commit","-qm","fixture");sha=git("rev-parse","HEAD")
    key=runtime/"key.pem";cert=runtime/"cert.pem";port=runtime/"port"
    subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1","-subj","/CN=fixture.test","-addext","subjectAltName=DNS:fixture.test","-keyout",str(key),"-out",str(cert)],capture_output=True,check=True,timeout=20)
    p=plan(root,"node-fullstack",origin=origin,build_script="build")
    def execute(argv,cwd,env,timeout):
        r=subprocess.run(argv,cwd=cwd,env=env,capture_output=True,text=True,timeout=timeout)
        return CommandResult(r.returncode,r.stdout+r.stderr)
    worker=Worker(execute,credential_free=True,reviewed_commit=sha,environment={"PATH":os.environ["PATH"],"HOME":str(runtime)})
    def probe(root,source,plan):
        e={"PATH":os.environ["PATH"],"HOME":str(runtime),"FIXTURE_KEY":str(key),"FIXTURE_CERT":str(cert),"FIXTURE_PORT":str(port),"FIXTURE_COMMIT":sha}
        # Run the exact Node entry declared by the fixture's reviewed start script.
        with subprocess.Popen(["node","server.js"],cwd=root,env=e,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as proc:
            try:
                for _ in range(100):
                    if port.exists():break
                    if proc.poll() is not None:raise AssertionError("server stopped")
                    time.sleep(.05)
                args=["curl","--silent","--show-error","--fail","--noproxy","*","--cacert",str(cert),"--connect-to","fixture.test:443:127.0.0.1:"+port.read_text(),"--max-time","5"]
                html=subprocess.check_output(args+[origin+"/"],text=True)
                data=json.loads(subprocess.check_output(args+["-H","Content-Type: application/json","--data",'{"value":"roundtrip"}',origin+"/api/echo"],text=True))
                assert "fixture app" in html and data=={"value":"roundtrip","commit":sha}
                return {"origin":origin,"commit":sha,"https_verified":True,"backend_roundtrip":True,"evidence_id":"local-trusted-tls-fixture"}
            finally:proc.terminate();proc.wait(timeout=5)
    result=execute_plan(root,p,url,sha,"MIT",worker,deployment_probe=probe)
    assert result["status"]=="hosted-unpackaged" and result["deployment_verified"] and not result["runtime_verified"]
    assert len(result["commands"])==2 and all(x["exit_code"]==0 for x in result["commands"])
