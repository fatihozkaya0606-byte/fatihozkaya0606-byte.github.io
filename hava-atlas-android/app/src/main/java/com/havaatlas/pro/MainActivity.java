package com.havaatlas.pro;
import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.location.Location;
import android.location.LocationManager;
import android.location.LocationListener;
import android.util.Base64;
import android.webkit.*;
import android.widget.Toast;
import android.view.WindowInsets;
import androidx.core.content.FileProvider;
import androidx.webkit.WebViewAssetLoader;
import java.io.*;
public class MainActivity extends Activity {
 private WebView web;
 private String alertName;
 private double alertLat,alertLon;
 private boolean surfacePermissionPending=false;
 private final Handler weatherHandler=new Handler(Looper.getMainLooper());
 private boolean weatherVisible=false;
 private final Runnable weatherTick=new Runnable(){public void run(){if(!weatherVisible)return;if(PrecipAlertJob.active(MainActivity.this))new Thread(()->PrecipAlertJob.refreshForeground(MainActivity.this),"atlas-live-weather").start();weatherHandler.postDelayed(this,60000);}};
 private final Handler geoHandler=new Handler(Looper.getMainLooper());
 private LocationManager geoManager;
 private LocationListener geoListener;
 private Runnable geoTimeout;
 private int geoId=-1;
 private boolean geoPermissionPending=false;
 private GeolocationPermissions.Callback locationCallback;
 private String locationOrigin;
 private static final String ORIGIN="https://appassets.androidplatform.net";
 @Override public void onCreate(Bundle state){
 super.onCreate(state);
 getWindow().setStatusBarColor(0xff07162c); getWindow().setNavigationBarColor(0xff07162c);
 web=new WebView(this);web.setBackgroundColor(0xff07162c);
 android.widget.FrameLayout root=new android.widget.FrameLayout(this);
 root.setBackgroundColor(0xff07162c);
 root.addView(web,new android.widget.FrameLayout.LayoutParams(-1,-1));
 if(android.os.Build.VERSION.SDK_INT>=30){
  getWindow().setDecorFitsSystemWindows(false);
  root.setOnApplyWindowInsetsListener((v,insets)->{
   android.graphics.Insets i=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout());
   v.setPadding(i.left,i.top,i.right,i.bottom);
   return WindowInsets.CONSUMED;
  });
 }
 setContentView(root);
 root.requestApplyInsets();
 WebViewAssetLoader loader=new WebViewAssetLoader.Builder().addPathHandler("/assets/",new WebViewAssetLoader.AssetsPathHandler(this)).build();
 WebSettings settings=web.getSettings();settings.setJavaScriptEnabled(true);settings.setDomStorageEnabled(true);settings.setGeolocationEnabled(true);settings.setAllowFileAccess(false);settings.setAllowContentAccess(false);settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
 web.setWebViewClient(new WebViewClient(){
 @Override public WebResourceResponse shouldInterceptRequest(WebView v,WebResourceRequest r){return loader.shouldInterceptRequest(r.getUrl());}
 @Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest r){Uri u=r.getUrl();if("appassets.androidplatform.net".equals(u.getHost())&&"https".equals(u.getScheme()))return false;if(r.isForMainFrame()&&WrfActivity.isAllowed(u)){startActivity(new Intent(MainActivity.this,WrfActivity.class).setData(u));return true;}if(r.isForMainFrame()&&"https".equals(u.getScheme()))try{startActivity(new Intent(Intent.ACTION_VIEW,u));}catch(Exception ignored){}return true;}
 });
 web.setWebChromeClient(new WebChromeClient(){@Override public void onGeolocationPermissionsShowPrompt(String origin,GeolocationPermissions.Callback cb){if(!ORIGIN.equals(origin)&&!(ORIGIN+"/").equals(origin)){cb.invoke(origin,false,false);return;}if(checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION)==PackageManager.PERMISSION_GRANTED){cb.invoke(origin,true,false);return;}locationCallback=cb;locationOrigin=origin;requestPermissions(new String[]{Manifest.permission.ACCESS_FINE_LOCATION,Manifest.permission.ACCESS_COARSE_LOCATION},24);}});
 web.addJavascriptInterface(new ShareBridge(),"AndroidShare");
 web.addJavascriptInterface(new LocationBridge(),"AndroidLocation");
 web.addJavascriptInterface(new PrecipBridge(),"AndroidPrecip");
 web.loadUrl(ORIGIN+"/assets/index.html");
 }
 @Override public void onRequestPermissionsResult(int req,String[] p,int[] results){super.onRequestPermissionsResult(req,p,results);if(req==60){surfacePermissionPending=false;PrecipAlertJob.prefs(this).edit().putBoolean("statusTemp",PrecipAlertJob.permitted(this)).apply();AtlasWeatherWidget.update(this);alertResult("Ana ekran hava durumu açık.");return;}if(req==58){String n=alertName;alertName=null;if(n!=null&&PrecipAlertJob.permitted(this))enablePrecip(n,alertLat,alertLon);else alertResult("Bildirim izni verilmedi.");return;}if(req==24&&locationCallback!=null){locationCallback.invoke(locationOrigin,checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION)==PackageManager.PERMISSION_GRANTED,false);locationCallback=null;}if(req==25&&geoPermissionPending){geoPermissionPending=false;if(geoId>=0){if(hasLocation())readLocation();else finishLocation(null,"Konum izni verilmedi. Ayarlar > Uygulamalar > Hava Atlas Pro > İzinler bölümünden konumu açın.");}}}
 private void alertResult(String msg){if(web!=null&&!isFinishing())web.evaluateJavascript("if(window.atlasAlertResult)window.atlasAlertResult("+org.json.JSONObject.quote(msg)+")",null);}
 private void enablePrecip(String name,double lat,double lon){
  if(!PrecipAlertJob.permitted(this)){alertResult("Bildirimler kapalı. Telefon ayarlarından izin verin.");return;}
  synchronized(PrecipAlertJob.LOCK){
   PrecipAlertJob.prefs(this).edit().remove("weatherAt").remove("checked").remove("lastKind").remove("lastStart").remove("lastSent").putBoolean("enabled",true).putString("name",name).putLong("lat",Double.doubleToLongBits(lat)).putLong("lon",Double.doubleToLongBits(lon)).putLong("revision",System.currentTimeMillis()).commit();
  }
  if(!PrecipAlertJob.schedule(this,true)){PrecipAlertJob.disable(this);alertResult("Yağış kontrolü başlatılamadı.");return;}
  new Thread(()->PrecipAlertJob.refreshForeground(getApplicationContext()),"atlas-weather-enable").start();
  alertResult(name+" için yağış bildirimleri açık.");
 }
 public class PrecipBridge {
  @JavascriptInterface public String status(){
   android.content.SharedPreferences p=PrecipAlertJob.prefs(MainActivity.this);
   try{return new org.json.JSONObject().put("enabled",p.getBoolean("enabled",false)).put("surfaces",p.getBoolean("surfaces",false)).put("statusTemp",p.getBoolean("statusTemp",false)).put("permitted",PrecipAlertJob.permitted(MainActivity.this)).put("name",p.getString("name","")).put("lat",Double.longBitsToDouble(p.getLong("lat",0))).put("lon",Double.longBitsToDouble(p.getLong("lon",0))).toString();}catch(Exception e){return "{}";}
  }
  @JavascriptInterface public void enable(String name,double lat,double lon){
   if(name==null||name.trim().isEmpty()||name.length()>180||!Double.isFinite(lat)||!Double.isFinite(lon)||Math.abs(lat)>90||Math.abs(lon)>180)return;
   runOnUiThread(()->{
    if(isFinishing())return;
    if(android.os.Build.VERSION.SDK_INT>=33&&checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)!=PackageManager.PERMISSION_GRANTED){alertName=name;alertLat=lat;alertLon=lon;requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS},58);return;}
    enablePrecip(name,lat,lon);
   });
  }
  @JavascriptInterface public void surfaces(String name,double lat,double lon){
   if(name==null||name.trim().isEmpty()||name.length()>180||!Double.isFinite(lat)||!Double.isFinite(lon)||Math.abs(lat)>90||Math.abs(lon)>180)return;
   runOnUiThread(()->{
    if(isFinishing())return;
    synchronized(PrecipAlertJob.LOCK){PrecipAlertJob.prefs(MainActivity.this).edit().remove("weatherAt").remove("checked").remove("lastKind").remove("lastStart").remove("lastSent").putBoolean("surfaces",true).putBoolean("statusTemp",true).putString("name",name).putLong("lat",Double.doubleToLongBits(lat)).putLong("lon",Double.doubleToLongBits(lon)).putLong("revision",System.currentTimeMillis()).commit();}
    if(!PrecipAlertJob.schedule(MainActivity.this,true)){PrecipAlertJob.prefs(MainActivity.this).edit().putBoolean("surfaces",false).apply();alertResult("Ana ekran hava durumu başlatılamadı.");return;}
    AtlasWeatherWidget.update(MainActivity.this);
    new Thread(()->PrecipAlertJob.refreshForeground(getApplicationContext()),"atlas-weather-surface").start();
    if(android.os.Build.VERSION.SDK_INT>=33&&checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)!=PackageManager.PERMISSION_GRANTED&&!surfacePermissionPending){surfacePermissionPending=true;requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS},60);}else alertResult("Ana ekran hava durumu açık.");
   });
  }
  @JavascriptInterface public void stopSurfaces(){runOnUiThread(()->{synchronized(PrecipAlertJob.LOCK){PrecipAlertJob.prefs(MainActivity.this).edit().putBoolean("surfaces",false).putBoolean("statusTemp",false).apply();}if(!PrecipAlertJob.active(MainActivity.this))PrecipAlertJob.disable(MainActivity.this);AtlasWeatherWidget.update(MainActivity.this);alertResult("Ana ekran hava durumu kapalı.");});}
  @JavascriptInterface public void pinWidget(){runOnUiThread(()->{try{android.appwidget.AppWidgetManager m=android.appwidget.AppWidgetManager.getInstance(MainActivity.this);if(m!=null&&m.isRequestPinAppWidgetSupported())m.requestPinAppWidget(new android.content.ComponentName(MainActivity.this,AtlasWeatherWidget.class),null,null);else alertResult("Ana ekrana uzun basıp Widget'lar bölümünden Hava Atlas Pro ekleyin.");}catch(Exception e){alertResult("Widget'lar menüsünden Hava Atlas Pro ekleyin.");}});}
  @JavascriptInterface public void wallpaper(){runOnUiThread(()->{try{startActivity(new Intent(android.app.WallpaperManager.ACTION_CHANGE_LIVE_WALLPAPER).putExtra(android.app.WallpaperManager.EXTRA_LIVE_WALLPAPER_COMPONENT,new android.content.ComponentName(MainActivity.this,AtlasWeatherWallpaper.class)));}catch(Exception e){alertResult("Telefonun canlı duvar kâğıtları menüsünden Hava Atlas Canlı seçin.");}});}
  @JavascriptInterface public void disable(){runOnUiThread(()->{alertName=null;PrecipAlertJob.disable(MainActivity.this);alertResult("Yağış bildirimleri kapatıldı.");});}
 }
 private boolean hasLocation(){return checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION)==PackageManager.PERMISSION_GRANTED||checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION)==PackageManager.PERMISSION_GRANTED;}
 public class LocationBridge {
  @JavascriptInterface public void locate(int id){runOnUiThread(()->{if(isFinishing()||web==null)return;cancelLocation();geoId=id;if(!hasLocation()){if(!geoPermissionPending){geoPermissionPending=true;requestPermissions(new String[]{Manifest.permission.ACCESS_FINE_LOCATION,Manifest.permission.ACCESS_COARSE_LOCATION},25);}return;}readLocation();});}
 }
 private void cancelLocation(){if(geoTimeout!=null)geoHandler.removeCallbacks(geoTimeout);geoTimeout=null;if(geoManager!=null&&geoListener!=null)try{geoManager.removeUpdates(geoListener);}catch(Exception ignored){}geoListener=null;}
 private void finishLocation(Location loc,String error){int id=geoId;geoId=-1;cancelLocation();if(id<0||web==null||isFinishing())return;String args=loc!=null?id+","+loc.getLatitude()+","+loc.getLongitude()+",''":id+",null,null,"+org.json.JSONObject.quote(error);web.evaluateJavascript("if(window.atlasNativeLocation)window.atlasNativeLocation("+args+")",null);}
 private void readLocation(){if(geoId<0)return;cancelLocation();geoManager=(LocationManager)getSystemService(LOCATION_SERVICE);if(geoManager==null){finishLocation(null,"Konum servisi kullanılamıyor.");return;}boolean fine=checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION)==PackageManager.PERMISSION_GRANTED;java.util.ArrayList<String> providers=new java.util.ArrayList<>();for(String provider:new String[]{LocationManager.NETWORK_PROVIDER,LocationManager.GPS_PROVIDER}){if(provider.equals(LocationManager.GPS_PROVIDER)&&!fine)continue;try{if(geoManager.isProviderEnabled(provider))providers.add(provider);}catch(Exception ignored){}}if(providers.isEmpty()){finishLocation(null,"Telefonun konum hizmetini açın. Gerekirse kesin konum izni verin ve yeniden deneyin.");return;}
 Location best=null;for(String provider:providers)try{Location last=geoManager.getLastKnownLocation(provider);if(last!=null&&System.currentTimeMillis()-last.getTime()>=0&&System.currentTimeMillis()-last.getTime()<=120000&&(best==null||last.getTime()>best.getTime()))best=last;}catch(Exception ignored){}
 if(best!=null){finishLocation(best,null);return;}
 final int requestId=geoId;geoListener=new LocationListener(){@Override public void onLocationChanged(Location location){if(geoId==requestId&&location!=null)finishLocation(location,null);}@Override public void onProviderEnabled(String p){}@Override public void onProviderDisabled(String p){}@Override public void onStatusChanged(String p,int status,Bundle extras){}};
 int active=0;for(String provider:providers)try{geoManager.requestLocationUpdates(provider,0L,0f,geoListener,Looper.getMainLooper());active++;}catch(Exception ignored){}
 if(active==0){finishLocation(null,"Konum sağlayıcısı başlatılamadı. İzinleri kontrol edin.");return;}
 geoTimeout=()->{if(geoId==requestId)finishLocation(null,"Konum bulunamadı. GPS ve interneti kontrol edip tekrar deneyin.");};geoHandler.postDelayed(geoTimeout,25000);
 }
 public class ShareBridge {
 @JavascriptInterface public void sharePng(String data){if(data==null||!data.startsWith("data:image/png;base64,")||data.length()>16000000)return;runOnUiThread(()->{try{File dir=new File(getCacheDir(),"shared");if(!dir.exists()&&!dir.mkdirs())throw new IOException("Dizin oluşturulamadı");File f=new File(dir,"hava-atlas-pro.png");try(FileOutputStream out=new FileOutputStream(f)){out.write(Base64.decode(data.substring(data.indexOf(',')+1),Base64.DEFAULT));}Uri uri=FileProvider.getUriForFile(MainActivity.this,getPackageName()+".files",f);Intent send=new Intent(Intent.ACTION_SEND);send.setType("image/png");send.putExtra(Intent.EXTRA_STREAM,uri);send.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);send.setClipData(android.content.ClipData.newRawUri("Hava Atlas Pro",uri));startActivity(Intent.createChooser(send,"Tahmin görselini paylaş"));}catch(Exception e){Toast.makeText(MainActivity.this,"Paylaşım başarısız",Toast.LENGTH_LONG).show();}});}
 }
 @Override protected void onResume(){super.onResume();weatherVisible=true;weatherHandler.removeCallbacks(weatherTick);weatherHandler.post(weatherTick);if(PrecipAlertJob.active(this))PrecipAlertJob.schedule(this,false);AtlasWeatherWidget.update(this);if(web!=null){web.onResume();web.evaluateJavascript("if(typeof checkModelUpdates==='function')checkModelUpdates()",null);}}
 @Override protected void onPause(){weatherVisible=false;weatherHandler.removeCallbacks(weatherTick);if(web!=null)web.onPause();super.onPause();}
 @Override public void onDestroy(){weatherVisible=false;weatherHandler.removeCallbacks(weatherTick);geoId=-1;cancelLocation();if(web!=null){web.removeJavascriptInterface("AndroidLocation");web.removeJavascriptInterface("AndroidPrecip");web.removeJavascriptInterface("AndroidShare");web.destroy();web=null;}super.onDestroy();}
}
