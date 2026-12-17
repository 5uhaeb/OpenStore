import {browserMemoryClass,isConstrainedMemoryClass} from './memoryClass.mjs';
import {worldTimeFor} from './worldClock.mjs';
import {normalizeEarthquakeSnapshot} from './earthquakeRecords.mjs';
const C=globalThis.Cesium, $=id=>document.getElementById(id);
const status=$('status'), detail=$('detail');
let viewer, cityEntities=[], quakeEntities=[], hd=false, cloudsLayer=null, airEntities=[], liveBusy=false;
const show=(message)=>{status.textContent=message;};
const json=async path=>{const r=await fetch(path);if(!r.ok)throw new Error(path+' HTTP '+r.status);return r.json();};
const tick=()=>{$('clock').textContent=new Date(worldTimeFor('hud')()).toISOString().slice(11,19)+' UTC';};tick();setInterval(tick,1000);
function home(){viewer.camera.flyTo({destination:C.Cartesian3.fromDegrees(0,18,22000000),duration:0.7});}
function toggle(button,entities){const on=button.getAttribute('aria-pressed')!=='true';button.setAttribute('aria-pressed',String(on));for(const e of entities)e.show=on;viewer.scene.requestRender();}
function addCity([name,lat,lon,rank]){const e=viewer.entities.add({name,position:C.Cartesian3.fromDegrees(lon,lat),point:{pixelSize:rank===0?5:3,color:C.Color.CYAN,outlineColor:C.Color.BLACK,outlineWidth:1},label:{text:name,font:'11px sans-serif',fillColor:C.Color.WHITE,outlineColor:C.Color.BLACK,outlineWidth:2,style:C.LabelStyle.FILL_AND_OUTLINE,pixelOffset:new C.Cartesian2(7,-7),horizontalOrigin:C.HorizontalOrigin.LEFT,distanceDisplayCondition:new C.DistanceDisplayCondition(0,rank===0?13000000:6500000)}});e._labText=name;cityEntities.push(e);}
function addQuake(row){const mag=row.mag;const name='M'+mag.toFixed(1)+' '+(row.place||'Earthquake');const e=viewer.entities.add({name,position:C.Cartesian3.fromDegrees(row.lon,row.lat),point:{pixelSize:Math.min(16,5+mag),color:mag>=5?C.Color.ORANGERED:C.Color.GOLD,outlineColor:C.Color.BLACK,outlineWidth:1}});e._labText=name+'\n'+(row.time?new Date(row.time).toISOString():'Time unavailable')+'\nUSGS snapshot · depth '+(row.depthKm??'unknown')+' km';quakeEntities.push(e);}
async function start(){
 if(!C)throw new Error('Cesium library missing');
 const constrained=isConstrainedMemoryClass(browserMemoryClass());
 const imagery=await C.TileMapServiceImageryProvider.fromUrl(new URL('cesium/Assets/Textures/NaturalEarthII/',document.baseURI).href,{maximumLevel:2,credit:'Made with Natural Earth'});
 viewer=new C.Viewer('globe',{baseLayer:new C.ImageryLayer(imagery),terrainProvider:new C.EllipsoidTerrainProvider(),animation:false,timeline:false,geocoder:false,baseLayerPicker:false,homeButton:false,sceneModePicker:false,navigationHelpButton:false,fullscreenButton:false,infoBox:false,selectionIndicator:false,requestRenderMode:true,maximumRenderTimeChange:Infinity,targetFrameRate:30,skyBox:false,skyAtmosphere:false});
 viewer.resolutionScale=constrained?0.65:0.85;viewer.scene.globe.maximumScreenSpaceError=4;viewer.scene.globe.tileCacheSize=64;viewer.scene.fog.enabled=false;viewer.scene.globe.enableLighting=false;viewer.scene.screenSpaceCameraController.minimumZoomDistance=10000;
 viewer.scene.renderError.addEventListener((scene,error)=>show('Renderer error: '+String(error)));
 const [cities,feed]=await Promise.all([json('cities.json'),json('earthquakes.json')]);
 cities.places.forEach(addCity);const rows=normalizeEarthquakeSnapshot(feed);if(!rows)throw new Error('Invalid earthquake snapshot');rows.forEach(addQuake);
 $('snapshot').textContent='USGS snapshot generated '+new Date(feed.metadata.generated).toISOString()+' · '+rows.length+' earthquakes M2.5+.';
 $('home').onclick=home;$('cities').onclick=()=>toggle($('cities'),cityEntities);$('quakes').onclick=()=>toggle($('quakes'),quakeEntities);
 $('quality').onclick=()=>{hd=!hd;$('quality').setAttribute('aria-pressed',String(hd));viewer.resolutionScale=hd?1:(constrained?0.65:0.85);viewer.scene.requestRender();};
 viewer.screenSpaceEventHandler.setInputAction(m=>{const hit=viewer.scene.pick(m.position);const text=hit?.id?._labText;detail.hidden=!text;detail.textContent=text||'';},C.ScreenSpaceEventType.LEFT_CLICK);
 wireLive();home();viewer.scene.requestRender();show('');globalThis.__globeLab={ready:true,cityCount:cityEntities.length,quakeCount:quakeEntities.length,offline:true,viewer};
}
$('about').onclick=()=>$('info').showModal();$('close').onclick=()=>$('info').close();start().catch(e=>{show('Globe could not start: '+e.message);globalThis.__globeLab={ready:false,error:e.message};});

function center(step){const c=viewer.camera.positionCartographic;const snap=v=>Math.round(v/step)*step;return [Math.max(-85,Math.min(85,snap(C.Math.toDegrees(c.latitude)))),Math.max(-180,Math.min(180,snap(C.Math.toDegrees(c.longitude))))];}
const route=(name)=>'/__r2a_live/'+name;
function display(text){detail.hidden=false;detail.textContent=text;}
function erase(rows){for(const e of rows)viewer.entities.remove(e);rows.length=0;}
function wireLive(){
 const run=async(fn)=>{if(liveBusy)return;liveBusy=true;show('Fetching public data…');try{await fn();show('');}catch(e){show('Live data unavailable. Local globe remains usable. '+e.message);}finally{liveBusy=false;viewer.scene.requestRender();}};
 $('refresh').onclick=()=>run(async()=>{const feed=await json(route('quakes'));const rows=normalizeEarthquakeSnapshot(feed);if(!rows)throw new Error('Invalid USGS feed');erase(quakeEntities);rows.forEach(addQuake);$('quakes').setAttribute('aria-pressed','true');$('snapshot').textContent='USGS feed generated '+new Date(feed.metadata.generated).toISOString()+' · '+rows.length+' earthquakes.';display($('snapshot').textContent);});
 $('clouds').onclick=()=>run(async()=>{if(cloudsLayer){viewer.imageryLayers.remove(cloudsLayer,true);cloudsLayer=null;$('clouds').setAttribute('aria-pressed','false');return;}const provider=await C.SingleTileImageryProvider.fromUrl(route('clouds'),{rectangle:C.Rectangle.MAX_VALUE,credit:'NOAA nowCOAST / NESDIS satellite imagery'});cloudsLayer=viewer.imageryLayers.addImageryProvider(provider);cloudsLayer.alpha=.6;$('clouds').setAttribute('aria-pressed','true');display('NOAA satellite cloud mosaic · fetched '+new Date().toISOString()+' · provider imagery may lag.');});
 $('weather').onclick=()=>run(async()=>{const [lat,lon]=center(1);const j=await json(route('weather/'+lat+'/'+lon));const x=j.current;if(!x||!Number.isFinite(x.temperature_2m))throw new Error('Invalid forecast');display('Weather model estimate · '+lat+'°, '+lon+'°\n'+x.temperature_2m+' °C · humidity '+x.relative_humidity_2m+'%\nWind '+x.wind_speed_10m+' km/h · WMO code '+x.weather_code+'\n'+x.time+' UTC · Open-Meteo, private preview only');});
 $('air').onclick=()=>run(async()=>{if(airEntities.length){erase(airEntities);$('air').setAttribute('aria-pressed','false');return;}const [lat,lon]=center(5);const j=await json(route('air/'+lat+'/'+lon));if(!Array.isArray(j.cells)||j.cells.length>500)throw new Error('Invalid air traffic response');for(const c of j.cells){if(!Number.isFinite(c.lat)||!Number.isFinite(c.lon)||!Number.isInteger(c.count)||c.count<1)continue;const e=viewer.entities.add({position:C.Cartesian3.fromDegrees(c.lon,c.lat),point:{pixelSize:Math.min(25,8+c.count),color:C.Color.LIME,outlineColor:C.Color.BLACK,outlineWidth:1},label:{text:String(c.count),font:'12px sans-serif',pixelOffset:new C.Cartesian2(0,-13)}});e._labText='Regional airborne reports: '+c.count+' · adsb.lol';airEntities.push(e);} $('air').setAttribute('aria-pressed',String(airEntities.length>0));display('Air traffic density · 100 nautical mile query near '+lat+'°, '+lon+'°\n'+j.count+' airborne reports in 1° cells · adsb.lol contributors · ODbL 1.0. Coverage varies; no individual identifiers.');});
}
