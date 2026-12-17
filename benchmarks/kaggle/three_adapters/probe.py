import os,sys,json,time,subprocess,pathlib,hashlib,zipfile,shutil
OUT=pathlib.Path('/kaggle/working'); ROOT=OUT/'engine'; report={'commit':'59f18e8839dae9d6754382950cbaf4c6ceac9121','tests':{},'dataset_apks':[],'release_approved':False}
def save():
    (OUT/'r2a-kaggle-report.json').write_text(json.dumps(report,indent=2))
def run(name,args,cwd=None,timeout=180):
    t=time.monotonic()
    try:
        r=subprocess.run(args,cwd=cwd,capture_output=True,text=True,timeout=timeout)
        report['tests'][name]={'exit':r.returncode,'seconds':round(time.monotonic()-t,2),'stdout_tail':r.stdout[-3500:],'stderr_tail':r.stderr[-1000:]}
    except Exception as e:report['tests'][name]={'error':str(e)[:250]}
    print(name,report['tests'][name],flush=True);save()
    return report['tests'][name].get('exit')==0
report['runtime']={'python':sys.version,'kvm':pathlib.Path('/dev/kvm').exists(),'cpu_count':os.cpu_count(),'adb':bool(shutil.which('adb'))}
run('gpu_inventory',['nvidia-smi','--query-gpu=name,memory.total,driver_version','--format=csv,noheader'])
# Use existing APK datasets as inputs. Check archive integrity, hashes and native library ABI.
for f in pathlib.Path('/kaggle/input').rglob('*.apk'):
    row={'file':f.name,'bytes':f.stat().st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()}
    try:
        with zipfile.ZipFile(f) as z:
            row.update(crc_ok=z.testzip() is None,manifest='AndroidManifest.xml' in z.namelist(),dex='classes.dex' in z.namelist(),abis=sorted({n.split('/')[1] for n in z.namelist() if n.startswith('lib/') and n.endswith('.so')}))
    except Exception as e:row['error']=str(e)
    report['dataset_apks'].append(row)
save()
if run('init',['git','init',str(ROOT)]) and run('remote',['git','remote','add','origin','https://github.com/5uhaeb/OpenStore.git'],ROOT) and run('fetch_pin',['git','fetch','--depth','1','origin',report['commit']],ROOT):
    if run('pin',['git','checkout','--detach','FETCH_HEAD'],ROOT):
        run('engine_regression',[sys.executable,'-m','pytest','-q'],ROOT,180)
        run('three_adapter_regression',[sys.executable,'-m','pytest','-q','tests/test_three_adapters.py','tests/test_touch_controls.py','tests/test_live_sources.py'],ROOT,120)
# GPU graphics computation smoke only, not Android or AI inference.
try:
    import torch
    assert torch.cuda.is_available()
    dev=torch.device('cuda:0'); n=512
    x=torch.linspace(-1,1,n,device=dev);y,x=torch.meshgrid(x,x,indexing='ij')
    t=time.monotonic();r2=x*x+y*y
    for _ in range(50):
        image=torch.sqrt(torch.clamp(1-r2,min=0))
    torch.cuda.synchronize()
    ref=torch.sqrt(torch.clamp(1-x.cpu()*x.cpu()-y.cpu()*y.cpu(),min=0))
    err=float((image.cpu()-ref).abs().max())
    report['tests']['gpu_graphics_math']={'pass':err<0.001,'device':torch.cuda.get_device_name(0),'max_error':err,'seconds':round(time.monotonic()-t,3),'note':'Synthetic sphere shading math, not WebGL or Android rendering'}
except Exception as e:report['tests']['gpu_graphics_math']={'pass':False,'error':str(e)[:200]}
save()
# Read-only provider probes, no location tracking.
try:
    import requests
    from PIL import Image
    import io
    urls={'radar':'https://nowcoast.noaa.gov/geoserver/observations/weather_radar/ows?service=WMS&version=1.1.1&request=GetMap&layers=conus_base_reflectivity_mosaic&styles=weather_radar_base_reflectivity&srs=EPSG:4326&bbox=-130,20,-60,55&width=1024&height=512&format=image/png&transparent=true','air_quality':'https://air-quality-api.open-meteo.com/v1/air-quality?latitude=40&longitude=-74&current=pm2_5,pm10,us_aqi&timezone=UTC','marine_weather':'https://marine-api.open-meteo.com/v1/marine?latitude=36&longitude=-122&current=wave_height,wave_direction,wave_period&timezone=UTC','elevation':'https://api.open-meteo.com/v1/elevation?latitude=40&longitude=-74'}
    for name,url in urls.items():
        try:
            r=requests.get(url,timeout=15,allow_redirects=False);r.raise_for_status()
            if name=='radar':
                im=Image.open(io.BytesIO(r.content));im.load();valid=im.size==(1024,512) and any(a!=b for a,b in im.convert('RGB').getextrema())
            else:
                j=r.json();fields={'air_quality':['pm2_5','pm10','us_aqi'],'marine_weather':['wave_height','wave_direction','wave_period']}
                valid=(len(j.get('elevation',[]))==1 and isinstance(j['elevation'][0],(int,float))) if name=='elevation' else all(isinstance(j.get('current',{}).get(v),(int,float)) for v in fields[name])
            report['tests'][name]={'http':r.status_code,'bytes':len(r.content),'pass':r.status_code==200 and valid}
        except Exception as e:report['tests'][name]={'pass':False,'error':str(e)[:180]}
    base='https://openstore-r2a-probe-1217.onrender.com'
    try:
        r=requests.get(base+'/healthz',timeout=35);p=requests.post(base+'/api/echo',json={'probe':'r2a'},timeout=15)
        report['tests']['hosted_https']={'get':r.status_code,'post':p.status_code,'pass':r.status_code==p.status_code==200 and r.json().get('ready') and p.json().get('ok')}
    except Exception as e:report['tests']['hosted_https']={'pass':False,'error':str(e)[:180]}
except Exception as e:report['tests']['provider_suite']={'pass':False,'error':str(e)[:180]}
report['limitations']=['No physical Android execution','GPU shading math is not device or WebGL parity','Direct provider checks are not Android WebView integration','Dataset APK CRC is not signature verification','No equivalent 10x benchmark']
save();print(json.dumps(report,indent=2),flush=True)
