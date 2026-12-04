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
  final Paint p=new Paint(Paint.ANTI_ALIAS_FLAG|Paint.FILTER_BITMAP_FLAG);
  final Random random=new Random(62026);
  final float[] xs=new float[160],ys=new float[160],speeds=new float[160],sizes=new float[160];
  boolean visible=false;long started=SystemClock.uptimeMillis();
  Bitmap farCloud,nearCloud;int cloudKey=Integer.MIN_VALUE;
  final AtlasPhotoSky photoSky=new AtlasPhotoSky(AtlasWeatherWallpaper.this);
  final Runnable tick=()->render();
  WeatherEngine(){for(int i=0;i<xs.length;i++){xs[i]=random.nextFloat();ys[i]=random.nextFloat();speeds[i]=.45f+random.nextFloat();sizes[i]=.35f+random.nextFloat();}}
  @Override public void onVisibilityChanged(boolean v){visible=v;handler.removeCallbacks(tick);if(v)render();}
  @Override public void onSurfaceChanged(SurfaceHolder h,int format,int width,int height){super.onSurfaceChanged(h,format,width,height);handler.removeCallbacks(tick);if(visible)render();}
  @Override public void onSurfaceDestroyed(SurfaceHolder h){visible=false;handler.removeCallbacks(tick);super.onSurfaceDestroyed(h);}
  @Override public void onDestroy(){visible=false;handler.removeCallbacks(tick);freeClouds();photoSky.release();super.onDestroy();}
  void freeClouds(){if(farCloud!=null)farCloud.recycle();if(nearCloud!=null)nearCloud.recycle();farCloud=nearCloud=null;cloudKey=Integer.MIN_VALUE;}
  void clouds(int code,boolean day){
   int key=(day?1000:0)+code;if(key==cloudKey)return;freeClouds();cloudKey=key;
   if(code<=0)return;
   double cover=code==1?.32:code==2?.64:code==3?.93:code==45||code==48?.87:.96;
   int w=720,h=420;
   farCloud=Bitmap.createBitmap(AtlasSkyTexture.cloud(w,h,162,day,cover,false),w,h,Bitmap.Config.ARGB_8888);
   nearCloud=Bitmap.createBitmap(AtlasSkyTexture.cloud(w,h,367,day,Math.max(.12,cover-.11),true),w,h,Bitmap.Config.ARGB_8888);
  }
  void layer(Canvas c,Bitmap b,float w,float top,float height,float offset,float scale){
   if(b==null)return;float tile=w*scale,dx=(offset%tile+tile)%tile;p.setAlpha(255);
   for(float x=-dx;x<w;x+=tile)c.drawBitmap(b,null,new RectF(x,top,x+tile+1,top+height),p);
  }
  void sky(Canvas c,float w,float h,boolean day,int code,float t){
   boolean storm=code>=51,fog=code==45||code==48;
   int top=day?(storm?0xff293c54:0xff125893):0xff030c20;
   int mid=day?(storm?0xff63758b:0xff5099c5):0xff142d4a;
   int bottom=day?(storm?0xffa4b4be:0xffc0e2ec):0xff55728e;
   p.setShader(new LinearGradient(0,0,0,h,new int[]{top,mid,bottom},new float[]{0,.60f,1},Shader.TileMode.CLAMP));c.drawRect(0,0,w,h,p);p.setShader(null);
   if(code<0)return;
   if(!day&&code<=2){for(int i=0;i<90;i++){float y=ys[i]*h*.58f,x=xs[i]*w;p.setColor(Color.argb((int)(95+70*(.5+.5*Math.sin(t*.6+i))),220,235,255));c.drawCircle(x,y,Math.max(.6f,w*.0014f*sizes[i]),p);}}
   if(day&&code<=2){float x=w*.76f,y=h*.18f,r=w*.26f;p.setShader(new RadialGradient(x,y,r,new int[]{0xc0fff3cc,0x28fff3cc,0x00fff3cc},null,Shader.TileMode.CLAMP));c.drawCircle(x,y,r,p);p.setShader(null);p.setColor(0xfff8f0d1);c.drawCircle(x,y,w*.063f,p);}
   clouds(code,day);
   layer(c,farCloud,w,-h*.11f,h*.88f,t*w*.005f,1.75f);
   layer(c,nearCloud,w,-h*.05f,h*.91f,t*w*.009f+0.37f*w,1.35f);
   if(fog){p.setShader(new LinearGradient(0,h*.3f,0,h,0x00c1d1de,0x99c1d1de,Shader.TileMode.CLAMP));c.drawRect(0,h*.3f,w,h,p);p.setShader(null);}
   if(code>=95&&((int)(t*10)%137==3)){p.setColor(0x35dcecff);c.drawRect(0,0,w,h,p);}
  }
  void hills(Canvas c,float w,float h,boolean day){
   for(int k=0;k<3;k++){Path path=new Path();path.moveTo(0,h);float base=h*(.81f+k*.055f),amp=h*(.075f-k*.012f);
    for(int i=0;i<=90;i++){float x=i*w/90f;double n=.58*Math.sin(i*.077+k*1.7)+.23*Math.sin(i*.22+k)+.15*Math.sin(i*.47+2*k);path.lineTo(x,base+(float)n*amp);}
    path.lineTo(w,h);path.close();p.setColor(day?new int[]{0xff547a8d,0xff365868,0xff203e4d}[k]:new int[]{0xff243a50,0xff14283a,0xff091a2c}[k]);c.drawPath(path,p);}
  }
  void precipitation(Canvas c,float w,float h,int code,float t){
   boolean snow=(code>=71&&code<=77)||code==85||code==86,rain=(code>=51&&code<=67)||(code>=80&&code<=82)||code>=95;if(!snow&&!rain)return;
   int count=code==71||code==51||code==61?65:160;
   for(int i=0;i<count;i++){float depth=sizes[i],x=((xs[i]+t*.018f*speeds[i]+(snow?.008f*(float)Math.sin(t*.9+i):0))%1+1)%1*w,y=(ys[i]+t*(snow?.027f:.32f)*speeds[i])%1*h;
    p.setColor(snow?Color.argb((int)(95+105*depth/1.35f),240,248,255):Color.argb((int)(50+115*depth/1.35f),188,224,248));
    if(snow)c.drawCircle(x,y,Math.max(.9f,w*.004f*depth),p);else{p.setStrokeWidth(Math.max(1,w*.0015f*depth));c.drawLine(x,y,x-w*.018f*depth,y+h*.027f*depth,p);}
   }
  }
  void text(Canvas c,String value,float y,float size,float w,boolean light){p.setTextAlign(Paint.Align.CENTER);p.setTypeface(Typeface.create(light?"sans-serif-light":"sans-serif-medium",Typeface.NORMAL));p.setTextSize(size);if(p.measureText(value)>w*.86f)p.setTextSize(size*w*.86f/p.measureText(value));p.setColor(0xfff5f9ff);p.setShadowLayer(5,0,2,0xaa061323);c.drawText(value,w*.5f,y,p);p.clearShadowLayer();}
  void render(){
   if(!visible)return;Canvas c=null;SurfaceHolder holder=getSurfaceHolder();
   try{
    c=holder.lockCanvas();if(c==null)return;float w=c.getWidth(),h=c.getHeight(),t=(SystemClock.uptimeMillis()-started)/1000f;
    SharedPreferences pref=PrecipAlertJob.prefs(AtlasWeatherWallpaper.this);boolean fresh=AtlasWeatherWidget.fresh(pref),day=pref.getBoolean("weatherDay",true);
    int code=fresh?pref.getInt("weatherCode",-1):-1;
    if(photoSky.ready())photoSky.draw(c,w,h,day,code,t);else{sky(c,w,h,day,code,t);hills(c,w,h,day);}
    precipitation(c,w,h,code,t);
    p.setShader(new LinearGradient(0,h*.11f,0,h*.43f,new int[]{0x00102235,0x24102235,0x00102235},null,Shader.TileMode.CLAMP));c.drawRect(0,h*.11f,w,h*.43f,p);p.setShader(null);
    String name=pref.getBoolean("surfaces",false)?pref.getString("name","Hava Atlas Pro"):"Hava Atlas Pro";
    name=name.replace(" (yakın ilçe)","");
    text(c,name,h*.182f,w*.043f,w,false);
    text(c,AtlasWeatherWidget.temp(pref),h*.304f,w*.205f,w,true);
    text(c,fresh?AtlasWeatherWidget.condition(code):"Güncel veri bekleniyor",h*.348f,w*.044f,w,false);
    text(c,fresh?"Open-Meteo · "+AtlasWeatherWidget.stamp(pref.getLong("weatherAt",0)):"Konumu uygulamadan seçin",h*.382f,w*.027f,w,true);
   }catch(Exception e){android.util.Log.w("AtlasWallpaper","Render failed",e);}finally{if(c!=null)try{holder.unlockCanvasAndPost(c);}catch(Exception ignored){}if(visible){handler.removeCallbacks(tick);handler.postDelayed(tick,66);}}
  }
 }
}
