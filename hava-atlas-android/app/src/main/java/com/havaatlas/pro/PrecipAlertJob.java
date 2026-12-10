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
 static final int PERIODIC=5801, IMMEDIATE=5802, NOTICE=5803, REPEAT=5805;
 static final long ALERT_INTERVAL=600;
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
   scheduleRepeat(c,false);
   return true;
  }catch(Exception e){android.util.Log.e("AtlasPrecip","JobScheduler registration failed",e);return false;}
 }
 static void scheduleRepeat(Context c,boolean replace){
  if(!prefs(c).getBoolean("enabled",false))return;
  JobScheduler js=c.getSystemService(JobScheduler.class);if(js==null)return;
  try{
   if(!replace&&js.getPendingJob(REPEAT)!=null)return;
   long last=prefs(c).getLong("riskCheckedV3",0),now=System.currentTimeMillis()/1000;
   long delay=last==0?ALERT_INTERVAL:Math.max(60,Math.min(ALERT_INTERVAL,last+ALERT_INTERVAL-now));
   js.schedule(new JobInfo.Builder(REPEAT,new ComponentName(c,PrecipAlertJob.class)).setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).setMinimumLatency(delay*1000L).setPersisted(true).build());
  }catch(Exception e){android.util.Log.w("AtlasPrecip","10 minute follow-up failed; periodic backup remains",e);}
 }
 static void disable(Context c){
  synchronized(LOCK){prefs(c).edit().putBoolean("enabled",false).commit();}
  JobScheduler js=c.getSystemService(JobScheduler.class);if(js!=null){js.cancel(REPEAT);if(!active(c)){js.cancel(PERIODIC);js.cancel(IMMEDIATE);}}
  NotificationManager nm=c.getSystemService(NotificationManager.class);if(nm!=null){nm.cancel(NOTICE);nm.cancel(5804);}
 }
 @Override public boolean onStartJob(JobParameters p){
  Thread t=new Thread(()->{
   boolean retry=false;
   try{refresh(this,false);}catch(Exception e){retry=true;android.util.Log.w("AtlasPrecip","Forecast check failed",e);}
   final boolean again=retry;
   new Handler(Looper.getMainLooper()).post(()->{if(running.remove(p)!=null){jobFinished(p,again);if(!again||p.getJobId()!=REPEAT)scheduleRepeat(this,p.getJobId()==REPEAT);}});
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
  if((!p.getBoolean("enabled",false)||now-p.getLong("riskCheckedV3",0)<ALERT_INTERVAL)&&now-p.getLong("checked",0)<(foreground?60:480)&&(!p.getBoolean("surfaces",false)||"ECMWF IFS".equals(p.getString("weatherSource",""))))return;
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

 private static final class DailyRisk {
  final String day; final long from,to;
  double rain=0,snow=0,peakRain=0,peakSnow=0,minTemp=Double.POSITIVE_INFINITY,maxGust=0;
  int rainHours=0,snowHours=0;
  long firstRain=0,firstSnow=0,firstFrost=0,firstWind=0,heavyRain=0,heavySnow=0;
  DailyRisk(String day,long from,long to){this.day=day;this.from=from;this.to=to;}
  void add(long end,double r,double s,double temp,double gust){
   if(end>=from&&end<to&&Double.isFinite(temp)){minTemp=Math.min(minTemp,temp);if(temp<=0&&firstFrost==0)firstFrost=end;}
   long start=end-3600;
   if(start<from||end>to)return;
   if(Double.isFinite(r)&&Double.isFinite(s)&&r>=0&&s>=0){
    double v=Math.max(0,r-s/0.7);rain+=v;rainHours++;peakRain=Math.max(peakRain,v);
    if(v>=.1&&firstRain==0)firstRain=start;
    if(v>=10&&heavyRain==0)heavyRain=start;
   }
   if(Double.isFinite(s)&&s>=0){snow+=s;snowHours++;peakSnow=Math.max(peakSnow,s);
    if(s>=.1&&firstSnow==0)firstSnow=start;if(s>=2&&heavySnow==0)heavySnow=start;
   }
   if(Double.isFinite(gust)&&gust>=0){maxGust=Math.max(maxGust,gust);if(gust>=75&&firstWind==0)firstWind=start;}
  }
  int rainLevel(){return rain>=50?4:rain>=20?3:rain>=5?2:rain>=.1?1:0;}
  int snowLevel(){return snow>=20?4:snow>=10?3:snow>=3?2:snow>=.1?1:0;}
 }
 private static String severity(int level){return new String[]{"","hafif","orta","kuvvetli","yoğun"}[level];}
 private static String dateKey(Calendar c){return String.format(Locale.ROOT,"%04d%02d%02d",c.get(Calendar.YEAR),c.get(Calendar.MONTH)+1,c.get(Calendar.DAY_OF_MONTH));}
 private static String decimal(double v){return String.format(new Locale("tr","TR"),"%.1f",v);}
 private static boolean riskNew(SharedPreferences p,String key,String scope,int level){String old=p.getString(key,"");return !old.startsWith(scope+"|")||level>p.getInt(key+"_level",0);}
 private static void addRisk(SharedPreferences p,SharedPreferences.Editor edit,ArrayList<String> items,String key,String scope,int level,String detail){
  if(level<=0)return;
  items.add(detail);edit.putString(key,scope+"|"+level).putInt(key+"_level",level);
 }
 private static void checkExtendedRisks(Context context,SharedPreferences p,long revision,long now,double lat,double lon) throws Exception {
  String scope=Long.toHexString(Double.doubleToLongBits(lat))+":"+Long.toHexString(Double.doubleToLongBits(lon));
  if(scope.equals(p.getString("riskScopeV3",""))&&now-p.getLong("riskCheckedV3",0)<ALERT_INTERVAL)return;
  JSONObject j=fetch("https://api.open-meteo.com/v1/forecast?latitude="+lat+"&longitude="+lon+"&models=ecmwf_ifs&hourly=temperature_2m,wind_gusts_10m,precipitation,snowfall&forecast_days=3&timeformat=unixtime&timezone=GMT");
  JSONObject h=j.getJSONObject("hourly");JSONArray time=h.getJSONArray("time"),temp=h.getJSONArray("temperature_2m"),gust=h.getJSONArray("wind_gusts_10m"),rain=h.getJSONArray("precipitation"),snow=h.getJSONArray("snowfall");
  int n=time.length();if(n<24||temp.length()!=n||gust.length()!=n||rain.length()!=n||snow.length()!=n)throw new IOException("Incomplete hourly forecast");
  for(int i=1;i<n;i++)if(time.getLong(i)-time.getLong(i-1)!=3600)throw new IOException("Non-hourly or missing forecast timestamps");
  Calendar midnight=Calendar.getInstance(TimeZone.getTimeZone("Europe/Istanbul"));midnight.setTimeInMillis(now*1000);midnight.set(Calendar.HOUR_OF_DAY,0);midnight.set(Calendar.MINUTE,0);midnight.set(Calendar.SECOND,0);midnight.set(Calendar.MILLISECOND,0);
  DailyRisk[] days=new DailyRisk[2];for(int d=0;d<2;d++){String day=dateKey(midnight);long from=midnight.getTimeInMillis()/1000;midnight.add(Calendar.DAY_OF_MONTH,1);long to=midnight.getTimeInMillis()/1000;days[d]=new DailyRisk(day,Math.max(from,((now+3599)/3600)*3600),to);}
  for(int i=0;i<n;i++){long ts=time.getLong(i);for(DailyRisk d:days)d.add(ts,rain.optDouble(i,Double.NaN),snow.optDouble(i,Double.NaN),temp.optDouble(i,Double.NaN),gust.optDouble(i,Double.NaN));}
  synchronized(LOCK){
   if(Thread.currentThread().isInterrupted()||!p.getBoolean("enabled",false)||p.getLong("revision",0)!=revision||!permitted(context))return;
   SharedPreferences.Editor edit=p.edit().putLong("riskCheckedV3",now).putString("riskScopeV3",scope);
   for(String key:p.getAll().keySet())if(key.startsWith("riskV2_")||(key.startsWith("riskV3_")&&!key.contains(days[0].day)&&!key.contains(days[1].day)))edit.remove(key);
   ArrayList<String> items=new ArrayList<>(),titles=new ArrayList<>();
   SimpleDateFormat fmt=new SimpleDateFormat("HH:mm",new Locale("tr","TR"));fmt.setTimeZone(TimeZone.getTimeZone("Europe/Istanbul"));
   for(int index=days.length-1;index>=0;index--){
    DailyRisk d=days[index];String when=index==0?"Bugün":"Yarın",key="riskV3_"+d.day+"_";
    long expected=(d.to-d.from)/3600;
    int rl=d.rainLevel(),sl=d.snowLevel();
    if(rl>0&&d.firstRain>0){
     String title=when+" "+severity(rl)+" yağmur";
     String total=d.rainHours==expected?" · "+(index==0?"Kalan gün":"Günlük")+" "+decimal(d.rain)+" mm":" · Geçerli saatler toplamı "+decimal(d.rain)+" mm (eksik veri)";
     int count=items.size();addRisk(p,edit,items,key+"rain",scope,rl,title+" · başlangıç "+fmt.format(new Date(d.firstRain*1000))+" · en yüksek "+decimal(d.peakRain)+" mm/sa"+total);
     if(items.size()>count)titles.add(when+" "+decimal(d.rain)+" mm "+severity(rl)+" yağmur"+(d.rainHours==expected?"":" (eksik)"));
    }
    if(sl>0&&d.firstSnow>0){
     String title=when+" "+severity(sl)+" kar";
     String total=d.snowHours==expected?" · "+(index==0?"Kalan gün":"Günlük")+" "+decimal(d.snow)+" cm":" · Geçerli saatler toplamı "+decimal(d.snow)+" cm (eksik veri)";
     int count=items.size();addRisk(p,edit,items,key+"snow",scope,sl,title+" · başlangıç "+fmt.format(new Date(d.firstSnow*1000))+" · en yüksek "+decimal(d.peakSnow)+" cm/sa"+total);
     if(items.size()>count)titles.add(when+" "+decimal(d.snow)+" cm "+severity(sl)+" kar"+(d.snowHours==expected?"":" (eksik)"));
    }
    if(d.firstFrost>0){int count=items.size();addRisk(p,edit,items,key+"frost",scope,1,when+" don riski · "+fmt.format(new Date(d.firstFrost*1000))+" · en düşük "+decimal(d.minTemp)+" °C");if(items.size()>count)titles.add(when+" don "+decimal(d.minTemp)+" °C");}
    if(d.firstWind>0){int count=items.size();addRisk(p,edit,items,key+"wind",scope,1,when+" kuvvetli rüzgâr · "+fmt.format(new Date(d.firstWind*1000))+" · hamle "+decimal(d.maxGust)+" km/sa");if(items.size()>count)titles.add(when+" rüzgâr "+decimal(d.maxGust)+" km/sa");}
   }
   if(!items.isEmpty()){
    NotificationManager nm=context.getSystemService(NotificationManager.class);if(nm==null)return;
    nm.createNotificationChannel(new NotificationChannel(CHANNEL,"Konuma özel yağış tahmini",NotificationManager.IMPORTANCE_DEFAULT));
    String name=p.getString("name","Seçilen konum");
    titles.sort(Comparator.comparingInt(s->s.startsWith("Yarın ")&&s.contains(" cm ")?0:s.startsWith("Yarın ")&&s.contains(" mm ")?1:s.startsWith("Yarın ")?2:3));
    String title="ECMWF · "+name;
    String detail=name+"\n"+String.join("\n",items)+"\nECMWF IFS (Open-Meteo) tahmini; kar miktarı yeni yağış toplamıdır, yerdeki kar kalınlığı değildir. Resmî MGM uyarısı değildir.";
    PendingIntent pi=PendingIntent.getActivity(context,5804,new Intent(context,MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP),PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
    Notification note=new Notification.Builder(context,CHANNEL).setSmallIcon(R.drawable.ic_atlas).setContentTitle(title).setContentText(String.join(" | ",titles)).setStyle(new Notification.BigTextStyle().bigText(detail)).setContentIntent(pi).setAutoCancel(true).build();nm.notify(5804,note);
   }else{NotificationManager nm=context.getSystemService(NotificationManager.class);if(nm!=null)nm.cancel(5804);}
   edit.apply();
  }
 }
}
