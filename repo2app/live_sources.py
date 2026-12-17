"""Opt-in, fixed provider routes for reviewed Android web apps."""
ALLOWED = ("usgs", "noaa-clouds", "weather-preview", "air-traffic")
def normalize_live_sources(sources):
    if sources is None: return []
    if not isinstance(sources, (list,tuple)) or not sources or any(not isinstance(x,str) or x not in ALLOWED for x in sources) or len(set(sources))!=len(sources):
        raise ValueError("Expected distinct supported live source names")
    return sorted(sources)

def enabled_java(sources):
    return ",".join('"'+s+'"' for s in normalize_live_sources(sources)) if sources else ""

ROUTES_JAVA = r"""package APP_PACKAGE;
final class LiveRoutes {
    static String source(String path) {
        if("/__r2a_live/quakes".equals(path)) return "usgs";
        if("/__r2a_live/clouds".equals(path)) return "noaa-clouds";
        if(path==null) return null;
        if(path.matches("/__r2a_live/weather/-?[0-9]{1,2}/-?[0-9]{1,3}")) return "weather-preview";
        if(path.matches("/__r2a_live/air/-?[0-9]{1,2}/-?[0-9]{1,3}")) return "air-traffic";
        return null;
    }
    static String url(String path) {
        String source=source(path);
        if(source==null) return null;
        if(source.equals("usgs")) return "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson";
        if(source.equals("noaa-clouds")) return "https://nowcoast.noaa.gov/geoserver/observations/satellite/ows?service=WMS&version=1.1.1&request=GetMap&layers=global_longwave_imagery_mosaic&styles=&srs=EPSG:4326&bbox=-180,-90,180,90&width=1024&height=512&format=image/png&transparent=true";
        String[] parts=path.split("/");
        int lat=Integer.parseInt(parts[3]),lon=Integer.parseInt(parts[4]);
        if(Math.abs(lat)>90 || Math.abs(lon)>180) return null;
        if(source.equals("air-traffic")) {
            if(lat%5!=0 || lon%5!=0) return null;
            return "https://api.adsb.lol/v2/point/"+lat+"/"+lon+"/100";
        }
        return "https://api.open-meteo.com/v1/forecast?latitude="+lat+"&longitude="+lon+"&current=temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m&timezone=UTC";
    }
}
"""

FETCH_JAVA = r"""package APP_PACKAGE;
import android.net.Uri;
import android.os.SystemClock;
import android.webkit.WebResourceResponse;
import java.io.*;
import java.net.URL;
import javax.net.ssl.HttpsURLConnection;
import java.util.*;
import org.json.*;

final class LiveFetch {
    private static final Set<String> ENABLED=new HashSet<>(Arrays.asList(new String[]{LIVE_ENABLED}));
    private static final LinkedHashMap<String,Entry> CACHE=new LinkedHashMap<>(16,0.75f,true);
    private static final HashMap<String,Long> LAST=new HashMap<>();
    private static final int LIMIT=2*1024*1024;
    private static final class Entry {
        final byte[] data; final long time; final String mime;
        Entry(byte[] d,long t,String m){data=d;time=t;mime=m;}
    }
    private static WebResourceResponse response(int code,String reason,String mime,byte[] data) {
        Map<String,String> headers=new HashMap<>();headers.put("Cache-Control","no-store");headers.put("X-Content-Type-Options","nosniff");
        return new WebResourceResponse(mime,mime.equals("application/json")?"UTF-8":null,code,reason,headers,new ByteArrayInputStream(data));
    }
    private static WebResourceResponse error(int code,String reason) {
        return response(code,reason,"application/json",("{\"error\":\""+reason+"\"}").getBytes(java.nio.charset.StandardCharsets.UTF_8));
    }
    static synchronized WebResourceResponse get(Uri uri) {
        String path=uri.getPath(),source=LiveRoutes.source(path);
        if(source==null || !ENABLED.contains(source) || uri.getEncodedQuery()!=null || uri.getFragment()!=null || !path.equals(uri.getEncodedPath()))return error(403,"Forbidden");
        String url=LiveRoutes.url(path);
        if(url==null)return error(400,"Invalid location");
        long now=SystemClock.elapsedRealtime();
        Entry e=CACHE.get(path);
        long ttl=source.equals("noaa-clouds")?600000:source.equals("weather-preview")?300000:source.equals("usgs")?120000:60000;
        if(e!=null && now-e.time<ttl)return response(200,"OK",e.mime,e.data);
        Long last=LAST.get(source);
        if(last!=null && now-last<15000)return error(429,"Rate limited");
        LAST.put(source,now);
        HttpsURLConnection connection=null;
        try {
            connection=(HttpsURLConnection)new URL(url).openConnection();
            connection.setInstanceFollowRedirects(false);connection.setConnectTimeout(7000);connection.setReadTimeout(10000);
            connection.setUseCaches(false);connection.setRequestProperty("User-Agent","OpenStore-GlobeLab/0.3 (https://github.com/5uhaeb/OpenStore)");
            connection.setRequestProperty("Accept",source.equals("noaa-clouds")?"image/png":"application/json");
            if(connection.getResponseCode()!=200)return error(502,"Provider unavailable");
            if(connection.getContentLength()>LIMIT)return error(502,"Response too large");
            String mime=source.equals("noaa-clouds")?"image/png":"application/json";
            String type=connection.getContentType();
            if(type==null || !type.toLowerCase(Locale.ROOT).startsWith(mime))return error(502,"Unexpected content");
            ByteArrayOutputStream out=new ByteArrayOutputStream();
            try(InputStream in=connection.getInputStream()){
                byte[] buf=new byte[8192];int count;
                while((count=in.read(buf))!=-1){if(out.size()+count>LIMIT)return error(502,"Response too large");out.write(buf,0,count);}
            }
            byte[] data=out.toByteArray();
            if(source.equals("air-traffic"))data=aggregate(data);
            if(source.equals("noaa-clouds")&&(data.length<8||data[0]!=(byte)137||data[1]!=80||data[2]!=78||data[3]!=71))return error(502,"Invalid image");
            e=new Entry(data,SystemClock.elapsedRealtime(),mime);
            CACHE.put(path,e);
            while(CACHE.size()>6)CACHE.remove(CACHE.keySet().iterator().next());
            return response(200,"OK",mime,data);
        }catch(Exception ex){return error(502,"Network unavailable");}
        finally{if(connection!=null)connection.disconnect();}
    }
    // Display regional traffic density only; never expose identifiers or individual tracks.
    private static byte[] aggregate(byte[] raw)throws JSONException {
        JSONObject input=new JSONObject(new String(raw,java.nio.charset.StandardCharsets.UTF_8));
        JSONArray aircraft=input.getJSONArray("ac"); if(aircraft.length()>5000)throw new JSONException("excess records");
        TreeMap<String,Integer> counts=new TreeMap<>();
        for(int i=0;i<aircraft.length();i++){
            JSONObject a=aircraft.optJSONObject(i);if(a==null)continue;
            if((a.optInt("dbFlags",0)&1)!=0)continue;
            double lat=a.optDouble("lat",Double.NaN),lon=a.optDouble("lon",Double.NaN);
            if(Double.isNaN(lat)||Double.isInfinite(lat)||Double.isNaN(lon)||Double.isInfinite(lon)||Math.abs(lat)>90||Math.abs(lon)>180)continue;
            if("ground".equals(a.optString("alt_baro")))continue;
            int x=Math.min(89,(int)Math.floor(lat)),y=Math.min(179,(int)Math.floor(lon));String key=x+","+y;
            counts.put(key,counts.containsKey(key)?counts.get(key)+1:1);
        }
        JSONArray cells=new JSONArray();int total=0;
        for(Map.Entry<String,Integer> e:counts.entrySet()){
            String[] xy=e.getKey().split(",");JSONObject c=new JSONObject();
            c.put("lat",Integer.parseInt(xy[0])+0.5);c.put("lon",Integer.parseInt(xy[1])+0.5);c.put("count",e.getValue());cells.put(c);total+=e.getValue();
        }
        JSONObject result=new JSONObject();result.put("cells",cells);result.put("count",total);result.put("receivedAt",System.currentTimeMillis());return result.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8);
    }
}
"""
