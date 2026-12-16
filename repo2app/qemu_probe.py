"""Offline controlled QEMU TCG guest probe. Not an arbitrary-code build service."""
import gzip
import hashlib
from pathlib import Path
import subprocess
import tempfile
import time

MARKER = "OPENSTORE_GUEST_EXEC_OK"

def _entry(name,mode,data=b"",ino=1):
    name=name.encode()
    fields=[ino,mode,0,0,1,0,len(data),0,0,0,0,len(name)+1,0]
    header=b"070701"+b"".join(f"{v:08x}".encode() for v in fields)+name+b"\0"
    return header+b"\0"*(-len(header)%4)+data+b"\0"*(-len(data)%4)

def initramfs(busybox):
    init=b"#!/bin/busybox sh\n/bin/busybox mount -t proc proc /proc\n/bin/busybox echo OPENSTORE_GUEST_EXEC_OK\n/bin/busybox uname -a\n/bin/busybox poweroff -f\n"
    return gzip.compress(_entry("bin",0o40755,ino=1)+_entry("proc",0o40555,ino=2)+
        _entry("bin/busybox",0o100755,busybox,3)+_entry("init",0o100755,init,4)+
        _entry("TRAILER!!!",0,ino=5),mtime=0)

def probe_command(kernel,ramdisk,qemu="qemu-system-x86_64"):
    return [qemu,"-accel","tcg","-m","256","-smp","1","-display","none",
            "-monitor","none","-serial","stdio","-no-reboot","-nic","none",
            "-sandbox","on,obsolete=deny,elevateprivileges=deny,spawn=deny,resourcecontrol=deny",
            "-kernel",str(kernel),"-initrd",str(ramdisk),"-append","console=ttyS0 quiet panic=1"]

def _verified(path,digest,limit):
    p=Path(path)
    if p.is_symlink() or not p.is_file() or p.stat().st_size>limit:
        raise ValueError("Invalid probe input")
    data=p.read_bytes()
    if hashlib.sha256(data).hexdigest()!=digest:
        raise ValueError("Probe input SHA-256 mismatch")
    return data

def run_probe(kernel,busybox,kernel_sha256,busybox_sha256,timeout=60):
    if not 1<=timeout<=120:
        raise ValueError("Invalid probe timeout")
    kern=_verified(kernel,kernel_sha256,64*1024*1024)
    bb=_verified(busybox,busybox_sha256,16*1024*1024)
    with tempfile.TemporaryDirectory(prefix="openstore-qemu-probe-") as tmp:
        root=Path(tmp)
        kernel_copy=root/"kernel";kernel_copy.write_bytes(kern)
        ramdisk=root/"initramfs.gz";ramdisk.write_bytes(initramfs(bb))
        start=time.monotonic()
        try:
            r=subprocess.run(probe_command(kernel_copy,ramdisk),stdin=subprocess.DEVNULL,
                             capture_output=True,text=True,timeout=timeout)
        except subprocess.TimeoutExpired:
            return {"status":"timeout","guest_execution_verified":False}
        passed=r.returncode==0 and MARKER in r.stdout.splitlines()
        return {"status":"guest-probe-passed" if passed else "failed",
                "guest_execution_verified":passed,"seconds":round(time.monotonic()-start,2),
                "exit_code":r.returncode,"log_tail":(r.stdout+r.stderr)[-2000:],
                "gradle_in_guest_verified":False,"production_isolation_verified":False}
