"""Offline static web APK wrapper, no remote network, no JS/native bridge.
Only operator-reviewed static frontends. Actual WebView runtime requires a device.
"""
from pathlib import Path
import tempfile
import shutil
import re
from xml.sax.saxutils import escape
from .direct_android import _build, _copy_tree, PACKAGE

JAVA=r'''package APP_PACKAGE;
import android.app.Activity;
import android.os.Bundle;
import android.net.Uri;
import android.webkit.*;
import java.io.*;
import java.net.URLConnection;

public class MainActivity extends Activity {
    private static final String HOST="appassets.androidplatform.net";
    private WebView web;
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        web=new WebView(this);
        WebSettings settings=web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setAllowFileAccessFromFileURLs(false);
        settings.setAllowUniversalAccessFromFileURLs(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setJavaScriptCanOpenWindowsAutomatically(false);
        settings.setSupportMultipleWindows(false);
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view,String url) {
                return !allowed(Uri.parse(url));
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                Uri uri=request.getUrl();
                if (!allowed(uri) || !"GET".equals(request.getMethod())) return denied();
                String path=uri.getPath();
                if (path==null || !path.startsWith("/www/")) return denied();
                String file=path.substring(5);
                if (file.isEmpty()) file="index.html";
                for(String part:file.split("/",-1)) {
                    if(part.isEmpty() || part.equals(".") || part.equals("..") || part.contains("\\")) return denied();
                }
                try {
                    String mime=URLConnection.guessContentTypeFromName(file);
                    if(file.endsWith(".js")) mime="application/javascript";
                    if(file.endsWith(".css")) mime="text/css";
                    if(file.endsWith(".woff")) mime="font/woff";
                    if(file.endsWith(".woff2")) mime="font/woff2";
                    if(file.endsWith(".wasm")) mime="application/wasm";
                    if(file.endsWith(".svg")) mime="image/svg+xml";
                    if(mime==null) mime="application/octet-stream";
                    return new WebResourceResponse(mime,mime.startsWith("text/")||mime.contains("javascript")?"UTF-8":null,getAssets().open("www/"+file));
                } catch(IOException e) { return denied(); }
            }
        });
        setContentView(web);
        web.loadUrl("https://"+HOST+"/www/index.html");
    }
    private boolean allowed(Uri u) {
        return "https".equals(u.getScheme()) && HOST.equals(u.getHost()) && u.getPort()==-1 && u.getUserInfo()==null;
    }
    private WebResourceResponse denied() {
        return new WebResourceResponse("text/plain","UTF-8",403,"Forbidden",java.util.Collections.<String,String>emptyMap(),new ByteArrayInputStream(new byte[0]));
    }
}'''
EXT={".html",".htm",".js",".mjs",".css",".json",".png",".jpg",".jpeg",".gif",".svg",".webp",".ico",".woff",".woff2",".ttf",".otf",".eot",".txt",".webmanifest",".wasm",".mp3",".ogg",".wav",".m4a",".aac",".mp4",".webm",".xml"}
def resolve_web_root(source, web_root="."):
    source=Path(source).resolve()
    if web_root==".":
        return source
    if not isinstance(web_root,str) or not web_root or len(web_root)>512:
        raise ValueError("Invalid web root")
    parts=web_root.split("/")
    if any(not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*",part) or part in {".",".."} for part in parts):
        raise ValueError("Unsafe web root")
    selected=source
    for part in parts:
        selected=selected/part
        if selected.is_symlink() or not selected.is_dir():
            raise ValueError("Web root must be a real source directory")
    return selected

def build_web(source,output,platform_jar,r8_jar,tools,source_url,commit,license_id,package,name,authorized=False,key_root=None,web_root=".",target_sdk=28):
    if not authorized: raise ValueError("Explicit reviewed-source authorization required")
    if not PACKAGE.fullmatch(package) or not name or len(name)>100: raise ValueError("Invalid application identity")
    if type(target_sdk) is not int or not 23<=target_sdk<=35:
        raise ValueError("Supported target SDK range is 23..35")
    platform_name=Path(platform_jar).parent.name
    match=re.fullmatch(r"android-(\d+)",platform_name)
    if match and target_sdk>int(match.group(1)) and target_sdk!=28:
        raise ValueError("Target SDK exceeds installed platform")
    repo_root=Path(source).resolve()
    source=resolve_web_root(repo_root,web_root)
    if not (source/"index.html").is_file() or (source/"index.html").is_symlink():
        raise ValueError("Browser-ready static index.html required")
    with tempfile.TemporaryDirectory(prefix="openstore-web-apk-") as t:
        project=Path(t)
        _copy_tree(source,project/"assets"/"www",EXT)
        # Preserve the upstream license in the signed artifact.
        for folder in (source,repo_root):
            for license_name in ("LICENSE","LICENSE.txt","LICENSE.md","COPYING"):
                candidate=folder/license_name
                if candidate.is_file() and not candidate.is_symlink():
                    shutil.copyfile(candidate,project/"LICENSE");break
            if (project/"LICENSE").is_file():break
        (project/"AndroidManifest.xml").write_text(
            '<?xml version="1.0" encoding="utf-8"?><manifest xmlns:android="http://schemas.android.com/apk/res/android" package="'+package+'" android:versionCode="1" android:versionName="1.0"><uses-sdk android:minSdkVersion="23" android:targetSdkVersion="'+str(target_sdk)+'"/><application android:label="'+escape(name, {'"':'&quot;'})+'" android:allowBackup="false" android:usesCleartextTraffic="false"><activity android:name=".MainActivity" android:exported="true"><intent-filter><action android:name="android.intent.action.MAIN"/><category android:name="android.intent.category.LAUNCHER"/></intent-filter></activity></application></manifest>')
        java=project/"src"/Path(*package.split("."))/"MainActivity.java"
        java.parent.mkdir(parents=True);java.write_text(JAVA.replace("APP_PACKAGE",package))
        result=_build(project,output,platform_jar,r8_jar,tools,source_url,commit,license_id,key_root)
        if not result.get("launchable_activity"): raise ValueError("Missing launchable activity")
        return result
