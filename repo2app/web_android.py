"""Offline static web APK wrapper, no remote network, no JS/native bridge.
Only operator-reviewed static frontends. Actual WebView runtime requires a device.
"""
from pathlib import Path
import tempfile
import shutil
import re
from xml.sax.saxutils import escape
from .direct_android import _build, _copy_tree, PACKAGE
from .touch_controls import normalize_controls, java_controls, JAVA as TOUCH_JAVA
from .live_sources import normalize_live_sources, enabled_java, ROUTES_JAVA, FETCH_JAVA

JAVA=r'''package APP_PACKAGE;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.os.Bundle;
import android.os.Build;
import android.net.Uri;
import android.view.View;
import android.view.Gravity;
import android.util.Log;
import android.widget.*;
import android.webkit.*;
import java.io.*;
import java.net.URLConnection;

public class MainActivity extends Activity {
    private static final String HOST="appassets.androidplatform.net";
    private WebView web;
    private boolean linkPrompt;
    ASSET_ALIAS_FIELD
    TOUCH_FIELD
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        try {
            setup(state);
        } catch (RuntimeException | LinkageError failure) {
            Log.e("OpenStore", "Wrapper startup failed", failure);
            TextView error=new TextView(this);
            error.setText("OpenStore startup error (vAPP_VERSION)\n"+failure.getClass().getSimpleName()+"\n"+String.valueOf(failure.getMessage()));
            error.setPadding(24,48,24,24);
            setContentView(error);
        }
    }
    private void setup(Bundle state) {
        ASSET_ALIAS_LOAD
        LinearLayout root=new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(0xffffffff);
        APPLY_INSETS
        LinearLayout toolbar=new LinearLayout(this);
        toolbar.setGravity(Gravity.CENTER_VERTICAL);
        toolbar.setBackgroundColor(0xfff4f4f5);
        int pad=(int)(12*getResources().getDisplayMetrics().density);
        toolbar.setPadding(pad,0,pad,0);
        Button back=new Button(this);
        back.setText("Back");
        back.setContentDescription("Go back");
        back.setOnClickListener(new View.OnClickListener() { public void onClick(View v) { onBackPressed(); }});
        toolbar.addView(back,new LinearLayout.LayoutParams(-2,-2));
        TextView title=new TextView(this);
        title.setText(getTitle()+" · vAPP_VERSION");
        title.setTextColor(0xff202124);
        title.setTextSize(18);
        title.setPadding(pad,0,0,0);
        toolbar.addView(title,new LinearLayout.LayoutParams(0,-2,1));
        root.addView(toolbar,new LinearLayout.LayoutParams(-1,-2));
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
                return navigate(Uri.parse(url),true);
            }
            // API 24+ callback; no Override annotation for API 23 compilation.
            public boolean shouldOverrideUrlLoading(WebView view,WebResourceRequest request) {
                Uri uri=request.getUrl();
                if (!request.isForMainFrame()) return !allowed(uri);
                return navigate(uri,request.hasGesture());
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                Uri uri=request.getUrl();
                if (!allowed(uri) || !"GET".equals(request.getMethod())) return denied();
                LIVE_FETCH
                String path=uri.getPath();
                String file=LocalAssetPath.resolve(path,uri.getEncodedPath());
                if(file==null) return denied();
                try {
                    String mime=URLConnection.guessContentTypeFromName(file);
                    if(file.endsWith(".js") || file.endsWith(".mjs")) mime="application/javascript";
                    if(file.endsWith(".css")) mime="text/css";
                    if(file.endsWith(".woff")) mime="font/woff";
                    if(file.endsWith(".woff2")) mime="font/woff2";
                    if(file.endsWith(".wasm")) mime="application/wasm";
                    if(file.endsWith(".svg")) mime="image/svg+xml";
                    if(file.endsWith(".json") || file.endsWith(".webmanifest")) mime="application/json";
                    if(mime==null) mime="application/octet-stream";
                    return new WebResourceResponse(mime,mime.startsWith("text/")||mime.contains("javascript")||mime.contains("json")?"UTF-8":null,getAssets().open("www/"+ASSET_ALIAS_RESOLVE));
                } catch(IOException e) { return denied(); }
            }
        });
        root.addView(web,new LinearLayout.LayoutParams(-1,0,1));
        TOUCH_SETUP
        setContentView(root);
        root.requestApplyInsets();
        if (state==null || web.restoreState(state)==null)
            web.loadUrl("https://"+HOST+"/ENTRY_PAGE");
    }
    TOUCH_LIFECYCLE
    @Override public void onBackPressed() {
        if (web!=null && web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }
    @Override protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state);
        if(web!=null) web.saveState(state);
    }
    private boolean navigate(Uri u,boolean gesture) {
        if(allowed(u)) {
            String path=u.getPath();
            String file=LocalAssetPath.resolve(path,u.getEncodedPath());
            // Redirect only existing local directory indexes; preserve query and fragment.
            if(file!=null && !path.endsWith("/") && !assetExists(file) && assetExists(file+"/index.html")) {
                web.loadUrl(u.buildUpon().encodedPath(u.getEncodedPath()+"/").build().toString());
                return true;
            }
            return false;
        }
        String scheme=u.getScheme();
        if(gesture && ("https".equalsIgnoreCase(scheme)||"http".equalsIgnoreCase(scheme))
            && u.getHost()!=null && !HOST.equalsIgnoreCase(u.getHost())
            && u.getUserInfo()==null && u.toString().length()<=2048 && !linkPrompt) {
            linkPrompt=true;
            AlertDialog dialog=new AlertDialog.Builder(this)
                .setTitle("Open external link?")
                .setMessage(u.toString())
                .setNegativeButton("Cancel",null)
                .setPositiveButton("Open browser",new android.content.DialogInterface.OnClickListener() { public void onClick(android.content.DialogInterface d,int w) {
                    Intent intent=new Intent(Intent.ACTION_VIEW,u);
                    intent.addCategory(Intent.CATEGORY_BROWSABLE);
                    try {startActivity(intent);}
                    catch(ActivityNotFoundException e){Toast.makeText(MainActivity.this,"No browser available",Toast.LENGTH_SHORT).show();}
                }}).create();
            dialog.setOnDismissListener(new android.content.DialogInterface.OnDismissListener() { public void onDismiss(android.content.DialogInterface d) { linkPrompt=false; }});
            dialog.show();
        }
        return true;
    }
    private boolean allowed(Uri u) {
        return "https".equals(u.getScheme()) && HOST.equals(u.getHost()) && u.getPort()==-1
            && u.getUserInfo()==null && LocalAssetPath.resolve(u.getPath(),u.getEncodedPath())!=null;
    }
    private boolean assetExists(String file) {
        try(InputStream ignored=getAssets().open("www/"+ASSET_ALIAS_RESOLVE)) {return true;}
        catch(IOException failure) {return false;}
    }
    private WebResourceResponse denied() {
        return new WebResourceResponse("text/plain","UTF-8",403,"Forbidden",java.util.Collections.<String,String>emptyMap(),new ByteArrayInputStream(new byte[0]));
    }
}'''
LOCAL_ASSET_PATH='package APP_PACKAGE;\n\nfinal class LocalAssetPath {\n    private LocalAssetPath() {}\n    static String resolve(String path,String encoded) {\n        if(path==null || encoded==null || !path.startsWith("/") || path.length()>2048) return null;\n        String lower=encoded.toLowerCase(java.util.Locale.ROOT);\n        // Avoid ambiguous separators, nested encodings and control characters.\n        if(lower.contains("%2f") || lower.contains("%5c") || lower.contains("%25")) return null;\n        String file=path.substring(1);\n        if(file.isEmpty() || file.endsWith("/")) file+="index.html";\n        for(String part:file.split("/",-1)) {\n            if(part.isEmpty() || part.equals(".") || part.equals("..") || part.contains("\\\\") || part.contains("%")) return null;\n            for(int i=0;i<part.length();i++) if(Character.isISOControl(part.charAt(i))) return null;\n        }\n        return file;\n    }\n}'
MODERN_INSETS=r'''if(Build.VERSION.SDK_INT>=30) {
            getWindow().setDecorFitsSystemWindows(false);
            root.setOnApplyWindowInsetsListener(new View.OnApplyWindowInsetsListener() { public android.view.WindowInsets onApplyWindowInsets(View v, android.view.WindowInsets insets) {
                android.graphics.Insets bars=insets.getInsets(android.view.WindowInsets.Type.systemBars()
                    |android.view.WindowInsets.Type.displayCutout()|android.view.WindowInsets.Type.ime());
                v.setPadding(bars.left,bars.top,bars.right,bars.bottom);
                return android.view.WindowInsets.CONSUMED;
            }});
            android.view.WindowInsetsController controller=getWindow().getInsetsController();
            if(controller!=null) controller.setSystemBarsAppearance(
                android.view.WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS|android.view.WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS,
                android.view.WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS|android.view.WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS);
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

def build_web(source,output,platform_jar,r8_jar,tools,source_url,commit,license_id,package,name,authorized=False,key_root=None,web_root=".",target_sdk=28,entry_page="index.html",version_code=1,touch_controls=None,live_sources=None,dedup_assets=False):
    live_sources=normalize_live_sources(live_sources)
    touch_controls=normalize_controls(touch_controls)
    if not authorized: raise ValueError("Explicit reviewed-source authorization required")
    if not PACKAGE.fullmatch(package) or not name or len(name)>100: raise ValueError("Invalid application identity")
    if type(target_sdk) is not int or not 23<=target_sdk<=35:
        raise ValueError("Supported target SDK range is 23..35")
    platform_name=Path(platform_jar).parent.name
    match=re.fullmatch(r"android-(\d+)",platform_name)
    compile_sdk=int(match.group(1)) if match else 0
    if match and target_sdk>compile_sdk and target_sdk!=28:
        raise ValueError("Target SDK exceeds installed platform")
    if target_sdk>=30 and compile_sdk<30:
        raise ValueError("Modern wrapper requires an identified API 30+ compile platform")
    if type(version_code) is not int or not 1<=version_code<=2100000000:
        raise ValueError("Invalid version code")
    if not isinstance(entry_page,str) or len(entry_page)>512 or not entry_page.endswith((".html",".htm")) or any(not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*",x) for x in entry_page.split("/")):
        raise ValueError("Invalid entry page")
    repo_root=Path(source).resolve()
    source=resolve_web_root(repo_root,web_root)
    selected=source
    for part in entry_page.split("/"):
        selected=selected/part
        if selected.is_symlink():
            raise ValueError("Entry page symlink forbidden")
    if not selected.is_file():
        raise ValueError("Browser-ready static entry page required")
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
        if not (project/"assets"/"www"/entry_page).is_file():
            raise ValueError("Entry page not included in bundle")
        dedup_report=None
        if dedup_assets:
            from .asset_dedup import deduplicate
            dedup_report=deduplicate(project/"assets"/"www")
            dedup_assets=bool(dedup_report["duplicate_files"])
            if dedup_assets:(project/"assets"/"r2a-aliases.json").write_text(dedup_report["index"])
        back_attr=' android:enableOnBackInvokedCallback="false"' if compile_sdk>=33 else ''
        (project/"AndroidManifest.xml").write_text(
            '<?xml version="1.0" encoding="utf-8"?><manifest xmlns:android="http://schemas.android.com/apk/res/android" package="'+package+'" android:versionCode="'+str(version_code)+'" android:versionName="'+str(version_code)+'.0"><uses-sdk android:minSdkVersion="23" android:targetSdkVersion="'+str(target_sdk)+'"/>'+('<uses-permission android:name="android.permission.INTERNET"/>' if live_sources else '')+'<application android:label="'+escape(name, {'"':'&quot;'})+'" android:theme="@android:style/Theme.Material.Light.NoActionBar"'+back_attr+' android:allowBackup="false" android:usesCleartextTraffic="false"><activity android:name=".MainActivity" android:exported="true" android:windowSoftInputMode="adjustResize"><intent-filter><action android:name="android.intent.action.MAIN"/><category android:name="android.intent.category.LAUNCHER"/></intent-filter></activity></application></manifest>')
        java=project/"src"/Path(*package.split("."))/"MainActivity.java"
        java.parent.mkdir(parents=True);java.write_text(JAVA.replace("ASSET_ALIAS_FIELD", "private org.json.JSONObject aliases;" if dedup_assets else "").replace("ASSET_ALIAS_LOAD", 'try(java.io.InputStream in=getAssets().open("r2a-aliases.json")){java.io.ByteArrayOutputStream out=new java.io.ByteArrayOutputStream();byte[] b=new byte[4096];int n;while((n=in.read(b))!=-1){if(out.size()+n>1048576)throw new java.io.IOException("Alias index too large");out.write(b,0,n);}aliases=new org.json.JSONObject(out.toString("UTF-8"));}catch(Exception e){throw new IllegalStateException("Invalid asset alias index",e);}' if dedup_assets else "").replace("ASSET_ALIAS_RESOLVE", "aliases.optString(file,file)" if dedup_assets else "file").replace("LIVE_FETCH",'if(uri.getPath().startsWith("/__r2a_live/")) return LiveFetch.get(uri);' if live_sources else "").replace("TOUCH_FIELD","private TouchControls controls;" if touch_controls else "").replace("TOUCH_SETUP",("settings.setUseWideViewPort(true); settings.setLoadWithOverviewMode(true); controls=new TouchControls(this,web,root);\n"+java_controls(touch_controls)) if touch_controls else "").replace("TOUCH_LIFECYCLE","@Override protected void onPause() { if(controls!=null) controls.releaseAll(); super.onPause(); } @Override public void onWindowFocusChanged(boolean focused) { super.onWindowFocusChanged(focused); if(!focused && controls!=null) controls.releaseAll(); }" if touch_controls else "").replace("APP_PACKAGE",package).replace("ENTRY_PAGE",entry_page).replace("APP_VERSION",str(version_code)).replace("APPLY_INSETS",MODERN_INSETS if compile_sdk>=30 and target_sdk>=35 else ""))
        if live_sources:
            (java.parent/"LiveRoutes.java").write_text(ROUTES_JAVA.replace("APP_PACKAGE",package))
            (java.parent/"LiveFetch.java").write_text(FETCH_JAVA.replace("APP_PACKAGE",package).replace("LIVE_ENABLED",enabled_java(live_sources)))
        if touch_controls: (java.parent/"TouchControls.java").write_text(TOUCH_JAVA.replace("APP_PACKAGE",package))
        (java.parent/"LocalAssetPath.java").write_text(LOCAL_ASSET_PATH.replace("APP_PACKAGE",package))
        result=_build(project,output,platform_jar,r8_jar,tools,source_url,commit,license_id,key_root)
        if not result.get("launchable_activity"): raise ValueError("Missing launchable activity")
        if dedup_report is not None: result["asset_deduplication"]={k:v for k,v in dedup_report.items() if k not in {"aliases","index"}}
        return result
