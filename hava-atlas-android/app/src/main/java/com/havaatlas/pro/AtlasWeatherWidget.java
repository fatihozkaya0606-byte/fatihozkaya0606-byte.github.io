package com.havaatlas.pro;
import android.app.*;
import android.appwidget.*;
import android.content.*;
import android.widget.RemoteViews;
import android.graphics.*;
import android.graphics.drawable.Icon;
import java.text.SimpleDateFormat;
import java.util.*;

public class AtlasWeatherWidget extends AppWidgetProvider {
 static final String CHANNEL="atlas_temperature_v1";
 static final int TEMP_NOTICE=6001;
 static String condition(int code){
  if(code==0)return "Açık";if(code==1)return "Az bulutlu";if(code==2)return "Parçalı bulutlu";if(code==3)return "Kapalı / Bulutlu";if(code==45||code==48)return "Sisli";if(code>=71&&code<=77||code==85||code==86)return "Kar yağışlı";if(code>=95)return "Gök gürültülü";if(code>=51&&code<=67||code>=80&&code<=82)return "Yağmurlu";return "Hava durumu";
 }
 static boolean fresh(SharedPreferences p){long age=System.currentTimeMillis()/1000-p.getLong("weatherAt",0);return "ECMWF IFS".equals(p.getString("weatherSource",""))&&p.getBoolean("surfaces",false)&&age>=-900&&age<=5400&&Float.isFinite(p.getFloat("weatherTemp",Float.NaN));}
 static String temp(SharedPreferences p){return fresh(p)?Math.round(p.getFloat("weatherTemp",0))+"°":"—°";}
 static String stamp(long sec){SimpleDateFormat f=new SimpleDateFormat("HH:mm",new Locale("tr","TR"));f.setTimeZone(TimeZone.getTimeZone("Europe/Istanbul"));return f.format(new Date(sec*1000));}
 static PendingIntent open(Context c){return PendingIntent.getActivity(c,6001,new Intent(c,MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP),PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);}
 static void update(Context c){
  SharedPreferences p=PrecipAlertJob.prefs(c);
  AppWidgetManager wm=AppWidgetManager.getInstance(c);
  if(wm!=null){
   RemoteViews v=new RemoteViews(c.getPackageName(),R.layout.atlas_weather_widget);
   v.setTextViewText(R.id.atlas_widget_place,p.getBoolean("surfaces",false)?p.getString("name","Hava Atlas Pro"):"Hava Atlas Pro");
   v.setTextViewText(R.id.atlas_widget_temp,temp(p));
   v.setTextViewText(R.id.atlas_widget_condition,fresh(p)?condition(p.getInt("weatherCode",-1)):p.getBoolean("surfaces",false)?"Güncel veri bekleniyor":"Uygulamadan konum seçin");
   v.setTextViewText(R.id.atlas_widget_time,fresh(p)?"ECMWF IFS · "+stamp(p.getLong("weatherAt",0)):"");
   v.setOnClickPendingIntent(R.id.atlas_widget_root,open(c));
   wm.updateAppWidget(new ComponentName(c,AtlasWeatherWidget.class),v);
  }
  NotificationManager nm=c.getSystemService(NotificationManager.class);
  if(nm==null)return;
  if(!p.getBoolean("surfaces",false)||!p.getBoolean("statusTemp",false)||!fresh(p)||!nm.areNotificationsEnabled()){nm.cancel(TEMP_NOTICE);return;}
  if(android.os.Build.VERSION.SDK_INT>=33&&c.checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS)!=android.content.pm.PackageManager.PERMISSION_GRANTED)return;
  nm.createNotificationChannel(new NotificationChannel(CHANNEL,"Üst çubuk sıcaklık",NotificationManager.IMPORTANCE_LOW));
  String text=temp(p);Bitmap b=Bitmap.createBitmap(96,96,Bitmap.Config.ARGB_8888);Canvas cv=new Canvas(b);Paint paint=new Paint(3);paint.setColor(Color.WHITE);paint.setTypeface(Typeface.create("sans-serif-condensed",Typeface.BOLD));paint.setTextAlign(Paint.Align.CENTER);paint.setTextSize(text.length()>3?38:49);cv.drawText(text,48,48-(paint.ascent()+paint.descent())/2,paint);
  try{nm.notify(TEMP_NOTICE,new Notification.Builder(c,CHANNEL).setSmallIcon(Icon.createWithBitmap(b)).setContentTitle(p.getString("name","Hava Atlas Pro")+" · "+text+"C").setContentText(condition(p.getInt("weatherCode",-1))+" · "+stamp(p.getLong("weatherAt",0))+" · ECMWF IFS").setContentIntent(open(c)).setOngoing(true).setOnlyAlertOnce(true).setShowWhen(false).build());}catch(SecurityException ignored){}
 }
 @Override public void onUpdate(Context c,AppWidgetManager wm,int[] ids){update(c);if(PrecipAlertJob.prefs(c).getBoolean("surfaces",false))PrecipAlertJob.schedule(c,true);}
}
