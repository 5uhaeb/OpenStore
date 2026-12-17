"""Internal reviewed compiled web bundle APK; no remote network or native bridge.

Preserves every logical asset, including nonstandard model and data formats.
This is an offline compatibility probe, not a full-stack conversion or release.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.sax.saxutils import escape
import hashlib
import shutil
import zipfile
from ..direct_android import _build, PACKAGE
from ..web_android import LOCAL_ASSET_PATH

MAX_FILES=20000
MAX_BYTES=512*1024*1024
MAX_SINGLE=64*1024*1024

def stage_bundle(root,assets):
    root=Path(root)
    if root.is_symlink() or not root.is_dir():raise ValueError("Regular bundle directory required")
    assets=Path(assets)
    if assets.exists() or assets.resolve().is_relative_to(root.resolve()):raise ValueError("Fresh separate asset stage required")
    if not (root/"index.html").is_file():raise ValueError("Compiled index.html required")
    inventory={};total=0
    for f in sorted(root.rglob("*")):
        if f.is_symlink():raise ValueError("Symlink in bundle")
        if not f.is_file():continue
        rel=f.relative_to(root).as_posix()
        if len(rel)>1024 or any(c in rel for c in ("\\","%","\n","\r","\t")):raise ValueError("Unsupported asset path")
        n=f.stat().st_size;total+=n
        if n>MAX_SINGLE or total>MAX_BYTES or len(inventory)>=MAX_FILES:raise ValueError("Bundle limits exceeded")
        # AAPT ignores dot-directories. Preserve build metadata outside the web root.
        if rel==".vite/manifest.json":dest="bundle-metadata/vite-manifest.json"
        else:
            if any(x.startswith(".") for x in rel.split("/")):raise ValueError("Unreviewed hidden asset")
            dest="www/"+rel
        out=assets/dest;out.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(f,out)
        inventory[rel]={"path":"assets/"+dest,"bytes":n,"sha256":hashlib.sha256(f.read_bytes()).hexdigest()}
    return inventory

JAVA=r"""package APP_PACKAGE;
import android.app.Activity;
import android.os.Bundle;
import android.net.Uri;
import android.webkit.*;
import java.io.*;
import java.net.URLConnection;
import java.util.HashMap;
import java.util.Map;
public final class MainActivity extends Activity {
    private static final String HOST="appassets.androidplatform.net";
    private WebView web;
    private boolean local(Uri u){return u!=null&&"https".equals(u.getScheme())&&HOST.equals(u.getHost())&&u.getPort()==-1&&u.getUserInfo()==null;}
    private WebResourceResponse deny(){return new WebResourceResponse("text/plain","UTF-8",403,"Offline test",new HashMap<String,String>(),new ByteArrayInputStream(new byte[0]));}
    private String mime(String f){
        if(f.endsWith(".js")||f.endsWith(".mjs"))return "application/javascript";
        if(f.endsWith(".css"))return "text/css";
        if(f.endsWith(".json")||f.endsWith(".webmanifest"))return "application/json";
        if(f.endsWith(".geojsonl"))return "application/x-ndjson";
        if(f.endsWith(".wasm"))return "application/wasm";
        if(f.endsWith(".glb"))return "model/gltf-binary";
        if(f.endsWith(".webp"))return "image/webp";
        if(f.endsWith(".svg"))return "image/svg+xml";
        if(f.endsWith(".woff2"))return "font/woff2";
        String m=URLConnection.guessContentTypeFromName(f);return m==null?"application/octet-stream":m;
    }
    @Override public void onCreate(Bundle b){
        super.onCreate(b);web=new WebView(this);setContentView(web);
        WebSettings s=web.getSettings();s.setJavaScriptEnabled(true);s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);s.setAllowContentAccess(false);s.setAllowFileAccessFromFileURLs(false);s.setAllowUniversalAccessFromFileURLs(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);s.setSupportMultipleWindows(false);s.setJavaScriptCanOpenWindowsAutomatically(false);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web,false);
        web.setWebChromeClient(new WebChromeClient(){
            @Override public void onPermissionRequest(PermissionRequest r){r.deny();}
            @Override public boolean onConsoleMessage(ConsoleMessage m){android.util.Log.d("R2AOffline",m.messageLevel()+" "+m.message().substring(0,Math.min(200,m.message().length())));return true;}
        });
        web.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView v,String url){return !local(Uri.parse(url));}
            @Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest req){return !local(req.getUrl());}
            @Override public void onReceivedSslError(WebView v,SslErrorHandler h,android.net.http.SslError e){h.cancel();}
            @Override public WebResourceResponse shouldInterceptRequest(WebView v,WebResourceRequest req){
                Uri u=req.getUrl();if(!local(u)||!"GET".equals(req.getMethod()))return deny();
                String f=LocalAssetPath.resolve(u.getPath(),u.getEncodedPath());if(f==null||f.startsWith("api/"))return deny();
                try{
                    String m=mime(f);Map<String,String> h=new HashMap<>();
                    h.put("X-Content-Type-Options","nosniff");
                    // Local only; network permission is absent, and navigations to external origins are denied.
                    h.put("Content-Security-Policy","default-src 'self' data: blob:; script-src 'self' 'unsafe-eval' 'unsafe-inline' blob:; style-src 'self' 'unsafe-inline'; connect-src 'self' blob: data:; worker-src 'self' blob:; object-src 'none'; base-uri 'self'; frame-src 'none'; form-action 'none'");
                    return new WebResourceResponse(m,m.startsWith("text/")||m.contains("javascript")||m.contains("json")?"UTF-8":null,200,"OK",h,getAssets().open("www/"+f));
                }catch(IOException e){return deny();}
            }
        });
        web.loadUrl("https://"+HOST+"/");
    }
    @Override protected void onDestroy(){if(web!=null)web.destroy();super.onDestroy();}
}
"""

def build_compiled_offline(bundle,output,platform,r8,tools,repository,commit,license_id,package,name,*,authorized=False,license_path=None,key_root=None):
    if authorized is not True:raise ValueError("Explicit reviewed internal build required")
    if not PACKAGE.fullmatch(package) or not isinstance(name,str) or not name.strip() or len(name)>100:raise ValueError("Invalid package identity")
    with TemporaryDirectory(prefix="r2a-compiled-") as tmp:
        p=Path(tmp);inventory=stage_bundle(bundle,p/"assets")
        (p/"AndroidManifest.xml").write_text('<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="'+package+'" android:versionCode="1" android:versionName="1.0"><uses-sdk android:minSdkVersion="23" android:targetSdkVersion="34"/><application android:label="'+escape(name,{'"':"&quot;"})+'" android:allowBackup="false" android:usesCleartextTraffic="false" android:theme="@android:style/Theme.Material.NoActionBar"><activity android:name=".MainActivity" android:exported="true"><intent-filter><action android:name="android.intent.action.MAIN"/><category android:name="android.intent.category.LAUNCHER"/></intent-filter></activity></application></manifest>')
        java=p/"src"/Path(*package.split("."));java.mkdir(parents=True)
        (java/"MainActivity.java").write_text(JAVA.replace("APP_PACKAGE",package))
        (java/"LocalAssetPath.java").write_text(LOCAL_ASSET_PATH.replace("APP_PACKAGE",package))
        if license_path:shutil.copyfile(license_path,p/"LICENSE")
        info=_build(p,output,platform,r8,tools,repository,commit,license_id,key_root)
        with zipfile.ZipFile(output) as z:
            if z.testzip() is not None:raise ValueError("APK archive integrity failure")
            for v in inventory.values():
                if hashlib.sha256(z.read(v["path"])).hexdigest()!=v["sha256"]:raise ValueError("Asset digest mismatch")
        return {**info,"offline_probe":True,"verified_asset_count":len(inventory),"asset_bytes":sum(x["bytes"] for x in inventory.values()),"runtime_verified":False,"requires_backend":True,"distribution_approved":False}
