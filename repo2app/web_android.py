"""Offline static web APK wrapper, no remote network, no JS/native bridge.
Only operator-reviewed static frontends. Actual WebView runtime requires a device.
"""
from pathlib import Path
import tempfile
import shutil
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
def build_web(source,output,platform_jar,r8_jar,tools,source_url,commit,license_id,package,name,authorized=False,key_root=None):
    if not authorized: raise ValueError("Explicit reviewed-source authorization required")
    if not PACKAGE.fullmatch(package) or not name or len(name)>100: raise ValueError("Invalid application identity")
    source=Path(source).resolve()
    if not (source/"index.html").is_file() or (source/"index.html").is_symlink():
        raise ValueError("Browser-ready static index.html required")
    with tempfile.TemporaryDirectory(prefix="openstore-web-apk-") as t:
        project=Path(t)
        _copy_tree(source,project/"assets"/"www",EXT)
        # Preserve the upstream license in the signed artifact.
        for license_name in ("LICENSE","LICENSE.txt","LICENSE.md"):
            candidate=source/license_name
            if candidate.is_file() and not candidate.is_symlink():
                shutil.copyfile(candidate,project/"LICENSE");break
        (project/"AndroidManifest.xml").write_text(
            '<?xml version="1.0" encoding="utf-8"?><manifest xmlns:android="http://schemas.android.com/apk/res/android" package="'+package+'" android:versionCode="1" android:versionName="1.0"><uses-sdk android:minSdkVersion="23" android:targetSdkVersion="28"/><application android:label="'+escape(name, {'"':'&quot;'})+'" android:allowBackup="false" android:usesCleartextTraffic="false"><activity android:name=".MainActivity" android:exported="true"><intent-filter><action android:name="android.intent.action.MAIN"/><category android:name="android.intent.category.LAUNCHER"/></intent-filter></activity></application></manifest>')
        java=project/"src"/Path(*package.split("."))/"MainActivity.java"
        java.parent.mkdir(parents=True);java.write_text(JAVA.replace("APP_PACKAGE",package))
        result=_build(project,output,platform_jar,r8_jar,tools,source_url,commit,license_id,key_root)
        if not result.get("launchable_activity"): raise ValueError("Missing launchable activity")
        return result
