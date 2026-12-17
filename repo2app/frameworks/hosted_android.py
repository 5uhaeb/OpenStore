"""Reviewed full-stack HTTPS client. No server secrets or arbitrary host navigation."""
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.sax.saxutils import escape
from repo2app.direct_android import _build, PACKAGE
from .fullstack import https_origin
import shutil

JAVA=r"""package APP_PACKAGE;
import android.app.Activity;
import android.os.Bundle;
import android.net.Uri;
import android.webkit.*;
import android.widget.*;
public class MainActivity extends Activity {
    private static final String ORIGIN="APP_ORIGIN";
    private WebView web;
    private boolean same(Uri u){return u!=null&&"https".equalsIgnoreCase(u.getScheme())&&u.getUserInfo()==null&&Uri.parse(ORIGIN).getHost().equalsIgnoreCase(u.getHost())&&(u.getPort()==-1||u.getPort()==443);}
    @Override public void onCreate(Bundle state){
        super.onCreate(state);web=new WebView(this);setContentView(web);
        WebSettings s=web.getSettings();s.setJavaScriptEnabled(true);s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);s.setAllowContentAccess(false);s.setAllowFileAccessFromFileURLs(false);s.setAllowUniversalAccessFromFileURLs(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);s.setSupportMultipleWindows(false);s.setJavaScriptCanOpenWindowsAutomatically(false);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web,false);
        web.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView v,String url){return !same(Uri.parse(url));}
            @Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest req){return req.isForMainFrame()&&!same(req.getUrl());}
            @Override public void onReceivedSslError(WebView v,SslErrorHandler h,android.net.http.SslError e){h.cancel();}
        });
        web.setWebChromeClient(new WebChromeClient(){@Override public void onPermissionRequest(PermissionRequest r){r.deny();}});
        web.loadUrl(ORIGIN+"/");
    }
    @Override public void onBackPressed(){if(web.canGoBack())web.goBack();else super.onBackPressed();}
    @Override protected void onDestroy(){if(web!=null)web.destroy();super.onDestroy();}
}
"""
def build_hosted(output,platform,r8,tools,repository,commit,license_id,package,name,origin,*,authorized=False,key_root=None,license_path=None):
    if not authorized:raise ValueError("Reviewed source and host required")
    origin=https_origin(origin)
    if not PACKAGE.fullmatch(package):raise ValueError("Invalid package")
    if not isinstance(name,str) or not name.strip() or len(name)>100:raise ValueError("Invalid label")
    with TemporaryDirectory(prefix="r2a-hosted-") as tmp:
        p=Path(tmp)
        (p/"AndroidManifest.xml").write_text('<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="'+package+'" android:versionCode="1" android:versionName="1.0"><uses-sdk android:minSdkVersion="23" android:targetSdkVersion="34"/><uses-permission android:name="android.permission.INTERNET"/><application android:label="'+escape(name,{'"':"&quot;"})+'" android:allowBackup="false" android:usesCleartextTraffic="false" android:theme="@android:style/Theme.Material.Light.NoActionBar"><activity android:name=".MainActivity" android:exported="true"><intent-filter><action android:name="android.intent.action.MAIN"/><category android:name="android.intent.category.LAUNCHER"/></intent-filter></activity></application></manifest>')
        java=p/"src"/Path(*package.split("."))/"MainActivity.java";java.parent.mkdir(parents=True);java.write_text(JAVA.replace("APP_PACKAGE",package).replace("APP_ORIGIN",origin))
        if license_path:shutil.copyfile(license_path,p/"LICENSE")
        return {**_build(p,output,platform,r8,tools,repository,commit,license_id,key_root),"origin":origin,"requires_backend":True,"device_verified":False}
