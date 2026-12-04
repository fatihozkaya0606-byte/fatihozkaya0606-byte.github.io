package com.havaatlas.pro;
import android.Manifest;
import android.app.*;
import android.app.job.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.os.*;
import org.json.*;
import java.net.*;
import java.io.*;
import java.util.*;
import java.text.SimpleDateFormat;

public class PrecipAlertJob extends JobService {
 static final String PREF="atlas_precip_alert", CHANNEL="atlas_precip_v1";
 static final int PERIODIC=5801, IMMEDIATE=5802, NOTICE=5803;
 static final Object LOCK=new Object();
 private static final java.util.concurrent.locks.ReentrantLock FETCH_LOCK=new java.util.concurrent.locks.ReentrantLock();
 static void refreshForeground(Context c){try{refresh(c.getApplicationContext(),true);}catch(Exception e){android.util.Log.w("AtlasPrecip","Foreground refresh failed",e);}}
 private final Map<JobParameters,Thread> running=new HashMap<>();
 static SharedPreferences prefs(Context c){return c.getSharedPreferences(PREF,MODE_PRIVATE);}
 static boolean permitted(Context c){
  NotificationManager nm=c.getSystemService(NotificationManager.class);
  if(Build.VERSION.SDK_INT>=33&&c.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)!=PackageManager.PERMISSION_GRANTED)return false;
  if(nm==null||!nm.areNotificationsEnabled())return false;
  NotificationChannel ch=nm.getNotificationChannel(CHANNEL);
  return ch==null||ch.getImportance()!=NotificationManager.IMPORTANCE_NONE;
 }
 static boolean active(Context c){SharedPreferences p=prefs(c);return p.getBoolean("enabled",false)||p.getBoolean("surfaces",false);}
 static boolean schedule(Context c,boolean immediate){
  JobScheduler js=c.getSystemService(JobScheduler.class);
  if(js==null)return false;
  ComponentName name=new ComponentName(c,PrecipAlertJob.class);
  try{
   if(js.getPendingJob(PERIODIC)==null&&js.schedule(new JobInfo.Builder(PERIODIC,name).setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).setPersisted(true).setPeriodic(15*60*1000L).build())!=JobScheduler.RESULT_SUCCESS)return false;
   if(immediate)js.schedule(new JobInfo.Builder(IMMEDIATE,name).setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).setMinimumLatency(0).build());
   return true;
  }catch(Exception e){android.util.Log.e("AtlasPrecip","JobScheduler registration failed",e);return false;}
 }
 static void disable(Context c){
  synchronized(LOCK){prefs(c).edit().putBoolean("enabled",false).commit();}
  JobScheduler js=c.getSystemService(JobScheduler.class);if(js!=null&&!active(c)){js.cancel(PERIODIC);js.cancel(IMMEDIATE);}
  NotificationManager nm=c.getSystemService(NotificationManager.class);if(nm!=null){nm.cancel(NOTICE);nm.cancel(5804);}
 }
 @Override public boolean onStartJob(JobParameters p){
  Thread t=new Thread(()->{
   boolean retry=false;
   try{refresh(this,false);}catch(Exception e){retry=true;android.util.Log.w("AtlasPrecip","Forecast check failed",e);}
   final boolean again=retry;
   new Handler(Looper.getMainLooper()).post(()->{if(running.remove(p)!=null)jobFinished(p,again);});
  },"atlas-precip");
  running.put(p,t);t.start();return true;
 }
 @Override public boolean onStopJob(JobParameters p){Thread t=running.remove(p);if(t!=null)t.interrupt();return active(this);}
 private static double[] numbers(JSONArray a){double[] r=new double[a.length()];for(int i=0;i<r.length;i++)r[i]=a.isNull(i)?Double.NaN:a.optDouble(i,Double.NaN);return r;}
 static void refresh(Context context,boolean foreground) throws Exception {
  if(!FETCH_LOCK.tryLock())return;
  try{check(context,foreground);}finally{FETCH_LOCK.unlock();}
 }
 private static JSONObject fetch(String u) throws Exception {
  HttpURLConnection conn=(HttpURLConnection)new URL(u).openConnection();conn.setConnectTimeout(12000);conn.setReadTimeout(12000);conn.setRequestProperty("Accept","application/json");conn.setInstanceFollowRedirects(false);
  JSONObject j;
  try{
   if(conn.getResponseCode()!=200)throw new IOException("HTTP "+conn.getResponseCode());
   try(InputStream in=conn.getInputStream();ByteArrayOutputStream out=new ByteArrayOutputStream()){byte[] b=new byte[4096];int n;while((n=in.read(b))!=-1){if(out.size()+n>262144)throw new IOException("oversize");out.write(b,0,n);}j=new JSONObject(out.toString("UTF-8"));}
  }finally{conn.disconnect();}
  return j;
 }
 private static void check(Context context,boolean foreground) throws Exception {
  SharedPreferences p=prefs(context);
  if(!active(context))return;
  long revision=p.getLong("revision",0), now=System.currentTimeMillis()/1000;
  if(now-p.getLong("checked",0)<(foreground?60:480)&&(!p.getBoolean("surfaces",false)||"ECMWF IFS".equals(p.getString("weatherSource",""))))return;
  double lat=Double.longBitsToDouble(p.getLong("lat",0)),lon=Double.longBitsToDouble(p.getLong("lon",0));
  if(!Double.isFinite(lat)||!Double.isFinite(lon)||Math.abs(lat)>90||Math.abs(lon)>180)return;
  if(p.getBoolean("surfaces",false))try{
   String currentUrl="https://api.open-meteo.com/v1/forecast?latitude="+lat+"&longitude="+lon+"&models=ecmwf_ifs&current=temperature_2m,weather_code,is_day,cloud_cover&timeformat=unixtime&timezone=GMT";
   JSONObject current=fetch(currentUrl).getJSONObject("current");
   double temp=current.optDouble("temperature_2m",Double.NaN),cover=current.optDouble("cloud_cover",Double.NaN);
   long at=current.optLong("time",0);int code=current.optInt("weather_code",-1),day=current.optInt("is_day",-1);
   if(!Double.isFinite(temp)||!Double.isFinite(cover)||cover<0||cover>100||at<=0||code<0||(day!=0&&day!=1))throw new IOException("Incomplete ECMWF current data");
   // Use ECMWF total cloud coverage to distinguish clear, partial and overcast; preserve precipitation/fog codes.
   code=AtlasSkyCondition.code(code,cover);
   synchronized(LOCK){
    if(Thread.currentThread().isInterrupted()||!active(context)||p.getLong("revision",0)!=revision)return;
    if(p.getBoolean("surfaces",false)){p.edit().putFloat("weatherTemp",(float)temp).putLong("weatherAt",at).putInt("weatherCode",code).putBoolean("weatherDay",day==1).putFloat("weatherCloud",(float)cover).putString("weatherSource","ECMWF IFS").apply();AtlasWeatherWidget.update(context);}
   }
  }catch(Exception e){android.util.Log.w("AtlasPrecip","ECMWF surface refresh failed; retaining only valid ECMWF cache",e);if(!p.getBoolean("enabled",false)||!permitted(context))throw e;}
  if(!p.getBoolean("enabled",false)||!permitted(context)){p.edit().putLong("checked",now).apply();return;}
  try{checkExtendedRisks(context,p,revision,now,lat,lon);}catch(Exception e){android.util.Log.w("AtlasPrecip","Extended risk check failed; precipitation check continues",e);}
  // Retain the existing short-range precipitation notification provider independently.
  JSONObject j=fetch("https://api.open-meteo.com/v1/forecast?latitude="+lat+"&longitude="+lon+"&minutely_15=rain,showers,snowfall&past_minutely_15=3&forecast_minutely_15=8&timeformat=unixtime&timezone=GMT");
  JSONObject v=j.getJSONObject("minutely_15");JSONArray t=v.getJSONArray("time");long[] end=new long[t.length()];for(int i=0;i<end.length;i++)end[i]=t.getLong(i);
  double[] snow=numbers(v.getJSONArray("snowfall")),rain=numbers(v.getJSONArray("rain")),showers=numbers(v.getJSONArray("showers"));
  now=System.currentTimeMillis()/1000;
  if(Thread.currentThread().isInterrupted()||end.length<2||end[end.length-1]<now+3600)throw new IOException("incomplete forecast");
  PrecipAlertLogic.Alert a=PrecipAlertLogic.find(now,end,snow,rain,showers);
  synchronized(LOCK){
   if(Thread.currentThread().isInterrupted()||!p.getBoolean("enabled",false)||p.getLong("revision",0)!=revision||!permitted(context))return;
   p.edit().putLong("checked",now).apply();
   if(a==null||PrecipAlertLogic.duplicate(a.kind,a.start,p.getString("lastKind",""),p.getLong("lastStart",0),p.getLong("lastSent",0),now))return;
   String name=p.getString("name","Seçilen konum");
   long minutes=Math.max(1,Math.round((a.start-now)/60.0));
   SimpleDateFormat fmt=new SimpleDateFormat("HH:mm",new Locale("tr","TR"));fmt.setTimeZone(TimeZone.getTimeZone("Europe/Istanbul"));
   String detail=name+" · Yaklaşık "+minutes+" dakika sonra ("+fmt.format(new Date(a.start*1000))+") "+a.kind.toLowerCase(new Locale("tr","TR"))+" bekleniyor. Open-Meteo tahmini.";
   NotificationManager nm=context.getSystemService(NotificationManager.class);
   if(nm==null)return;
   nm.createNotificationChannel(new NotificationChannel(CHANNEL,"Konuma özel yağış tahmini",NotificationManager.IMPORTANCE_DEFAULT));
   PendingIntent pi=PendingIntent.getActivity(context,5803,new Intent(context,MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP),PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
   Notification note=new Notification.Builder(context,CHANNEL).setSmallIcon(R.drawable.ic_atlas).setContentTitle(a.kind+" bekleniyor").setContentText(detail).setStyle(new Notification.BigTextStyle().bigText(detail)).setContentIntent(pi).setAutoCancel(true).build();
   nm.notify(NOTICE,note);
   p.edit().putString("lastKind",a.kind).putLong("lastStart",a.start).putLong("lastSent",now).apply();
  }
 }

 private static void checkExtendedRisks(Context context,SharedPreferences p,long revision,long now,double lat,double lon) throws Exception {
  if(now-p.getLong("riskChecked",0)<900)return;
  JSONObject j=fetch("https://api.open-meteo.com/v1/forecast?latitude="+lat+"&longitude="+lon+"&hourly=temperature_2m,wind_gusts_10m,precipitation,snowfall&forecast_days=2&timeformat=unixtime&timezone=GMT");
  JSONObject h=j.getJSONObject("hourly");JSONArray time=h.getJSONArray("time"),temp=h.getJSONArray("temperature_2m"),gust=h.getJSONArray("wind_gusts_10m"),precip=h.getJSONArray("precipitation"),snow=h.getJSONArray("snowfall");
  String[] kinds={"Don","Kuvvetli rüzgâr","Yoğun yağış","Yoğun kar"};double[] thresholds={0,75,10,2};JSONArray[] arrays={temp,gust,precip,snow};long[] first={0,0,0,0};
  for(int i=0;i<time.length();i++){
   long ts=time.optLong(i,0);if(ts<now||ts>now+86400)continue;
   for(int k=0;k<arrays.length;k++){double v=arrays[k].optDouble(i,Double.NaN);if(first[k]==0&&Double.isFinite(v)&&(k==0?v<=thresholds[k]:v>=thresholds[k]))first[k]=ts;}
  }
  synchronized(LOCK){
   if(Thread.currentThread().isInterrupted()||!p.getBoolean("enabled",false)||p.getLong("revision",0)!=revision||!permitted(context))return;
   SharedPreferences.Editor edit=p.edit().putLong("riskChecked",now);ArrayList<String> items=new ArrayList<>();
   SimpleDateFormat fmt=new SimpleDateFormat("dd.MM HH:mm",new Locale("tr","TR"));fmt.setTimeZone(TimeZone.getTimeZone("Europe/Istanbul"));
   for(int k=0;k<kinds.length;k++){String key="riskLast"+k;if(first[k]>0&&now-p.getLong(key,0)>=43200){items.add(kinds[k]+" · "+fmt.format(new Date(first[k]*1000)));edit.putLong(key,now);}}
   if(!items.isEmpty()){
    NotificationManager nm=context.getSystemService(NotificationManager.class);if(nm==null)return;
    nm.createNotificationChannel(new NotificationChannel(CHANNEL,"Konuma özel yağış tahmini",NotificationManager.IMPORTANCE_DEFAULT));
    String detail=p.getString("name","Seçilen konum")+" · "+String.join(" | ",items)+". Model tahmini; resmî meteorolojik uyarı değildir.";
    PendingIntent pi=PendingIntent.getActivity(context,5804,new Intent(context,MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP),PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
    Notification note=new Notification.Builder(context,CHANNEL).setSmallIcon(R.drawable.ic_atlas).setContentTitle("24 saatlik hava riski").setContentText(detail).setStyle(new Notification.BigTextStyle().bigText(detail)).setContentIntent(pi).setAutoCancel(true).build();nm.notify(5804,note);
   }
   edit.apply();
  }
 }
}
