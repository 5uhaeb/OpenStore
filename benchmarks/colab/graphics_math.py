"""Synthetic GPU shading-math check; not an Android/WebGL performance benchmark."""
import json
import torch

def run():
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA device required")
    results=[]
    for n in (512,1024,2048):
        x=torch.linspace(-1,1,n,device="cuda")
        y,x=torch.meshgrid(x,x,indexing="ij")
        r2=x*x+y*y
        for _ in range(3):
            image=torch.sqrt(torch.clamp(1-r2,min=0))
        torch.cuda.synchronize()
        a=torch.cuda.Event(enable_timing=True)
        b=torch.cuda.Event(enable_timing=True)
        a.record()
        for _ in range(50):
            image=torch.sqrt(torch.clamp(1-r2,min=0))
        b.record()
        torch.cuda.synchronize()
        ref=torch.sqrt(torch.clamp(1-x.cpu()*x.cpu()-y.cpu()*y.cpu(),min=0))
        error=float((image.cpu()-ref).abs().max())
        results.append({"resolution":n,"iterations":50,"gpu_ms_per_frame":round(a.elapsed_time(b)/50,4),"max_error":error,"pass":error<0.001})
    return {"device":torch.cuda.get_device_name(0),"results":results}

if __name__=="__main__":
    report=run()
    print(json.dumps(report,indent=2))
    raise SystemExit(0 if all(row["pass"] for row in report["results"]) else 1)
