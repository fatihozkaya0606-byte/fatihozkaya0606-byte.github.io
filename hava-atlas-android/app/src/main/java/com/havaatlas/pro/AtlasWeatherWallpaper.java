package com.havaatlas.pro;
import android.service.wallpaper.WallpaperService;
import android.view.SurfaceHolder;
import android.content.SharedPreferences;
import android.os.*;
import android.graphics.*;
import java.util.Random;

public class AtlasWeatherWallpaper extends WallpaperService {
 @Override public Engine onCreateEngine(){return new WeatherEngine();}
 class WeatherEngine extends Engine {
  final Handler handler=new Handler(Looper.getMainLooper());
  final Paint p=new Paint(3);final Random random=new Random(6026);
  final float[] xs=new float[100],ys=new float[100],speeds=new float[100];
  boolean visible=false;long started=SystemClock.uptimeMillis();
  final Runnable tick=()->render();
  WeatherEngine(){for(int i=0;i<xs.length;i++){xs[i]=random.nextFloat();ys[i]=random.nextFloat();speeds[i]=.5f+random.nextFloat();}}
  @Override public void onVisibilityChanged(boolean v){visible=v;handler.removeCallbacks(tick);if(v)render();}
  @Override public void onSurfaceChanged(SurfaceHolder h,int format,int width,int height){super.onSurfaceChanged(h,format,width,height);if(visible)render();}
  @Override public void onSurfaceDestroyed(SurfaceHolder h){visible=false;handler.removeCallbacks(tick);super.onSurfaceDestroyed(h);}
  @Override public void onDestroy(){visible=false;handler.removeCallbacks(tick);super.onDestroy();}
  void render(){
   if(!visible)return;Canvas c=null;SurfaceHolder holder=getSurfaceHolder();
   try{
    c=holder.lockCanvas();if(c==null)return;float w=c.getWidth(),h=c.getHeight(),t=(SystemClock.uptimeMillis()-started)/1000f;
    SharedPreferences pref=PrecipAlertJob.prefs(AtlasWeatherWallpaper.this);boolean fresh=AtlasWeatherWidget.fresh(pref),day=pref.getBoolean("weatherDay",true);
    int code=fresh?pref.getInt("weatherCode",-1):-1;boolean snow=(code>=71&&code<=77)||code==85||code==86,rain=(code>=51&&code<=67)||(code>=80&&code<=82)||code>=95,cloud=code>=1&&!snow&&!rain;
    int top=day?0xff184c82:0xff061021,bottom=day?0xff80c8e3:0xff29405f;
    if(snow||rain){top=0xff142d46;bottom=0xff526d88;}
    p.setShader(new LinearGradient(0,0,0,h,top,bottom,Shader.TileMode.CLAMP));c.drawRect(0,0,w,h,p);p.setShader(null);
    if(fresh&&code==0){p.setColor(day?0xffffdb88:0xffd9e8ff);c.drawCircle(w*.73f,h*.24f,w*.13f,p);}
    if(cloud||snow||rain){p.setColor(0x337de0ff);for(int i=0;i<8;i++){float x=((i*.31f+t*.005f)%1.4f-.2f)*w,y=h*(.16f+(i%3)*.11f);c.drawOval(x-w*.25f,y-w*.09f,x+w*.25f,y+w*.09f,p);}}
    if(snow||rain){p.setStrokeWidth(Math.max(1,w/420));p.setColor(snow?0xddeaf7ff:0x995ad0ff);for(int i=0;i<xs.length;i++){float x=(xs[i]+t*.018f*speeds[i])%1f*w,y=(ys[i]+t*(snow?.035f:.20f)*speeds[i])%1f*h;if(snow)c.drawCircle(x,y,Math.max(2,w*.003f*speeds[i]),p);else c.drawLine(x,y,x-w*.018f,y+h*.022f,p);}}
    p.setTextAlign(Paint.Align.CENTER);p.setColor(0xfff3faff);p.setTypeface(Typeface.create("sans-serif-light",Typeface.NORMAL));p.setTextSize(w*.19f);c.drawText(AtlasWeatherWidget.temp(pref),w*.5f,h*.29f,p);
    p.setTextSize(w*.042f);c.drawText(pref.getBoolean("surfaces",false)?pref.getString("name","Hava Atlas Pro"):"Hava Atlas Pro",w*.5f,h*.34f,p);
    p.setTextSize(w*.035f);c.drawText(fresh?AtlasWeatherWidget.condition(code)+" · "+AtlasWeatherWidget.stamp(pref.getLong("weatherAt",0)):"Güncel veri yok · Konum seçin",w*.5f,h*.38f,p);
   }catch(Exception e){android.util.Log.w("AtlasWallpaper","Render failed",e);}finally{if(c!=null)try{holder.unlockCanvasAndPost(c);}catch(Exception ignored){}if(visible)handler.postDelayed(tick,100);}
  }
 }
}
