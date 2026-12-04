package com.havaatlas.pro;

import android.content.Context;
import android.graphics.*;
import java.io.InputStream;

/** Photo-based decorative weather animation, not an observation camera. */
final class AtlasPhotoSky {
 private static final int COLS=36, ROWS=48;
 private final Bitmap scene;
 private final Paint p=new Paint(Paint.ANTI_ALIAS_FLAG|Paint.FILTER_BITMAP_FLAG);
 private final float[] mesh=new float[(COLS+1)*(ROWS+1)*2];
 private final ColorMatrixColorFilter daytime=new ColorMatrixColorFilter(new float[]{
  1.65f,0,0,0,39, 0,1.58f,0,0,48, 0,0,1.38f,0,51, 0,0,0,1,0});
 private final ColorMatrixColorFilter groundDay=new ColorMatrixColorFilter(new float[]{
  1.70f,0,0,0,12, 0,1.62f,0,0,19, 0,0,1.37f,0,22, 0,0,0,1,0});
 private final ColorMatrixColorFilter stormDay=new ColorMatrixColorFilter(new float[]{
  1.07f,0,0,0,15, 0,1.08f,0,0,19, 0,0,1.08f,0,20, 0,0,0,1,0});
 private final ColorMatrixColorFilter stormNight=new ColorMatrixColorFilter(new float[]{
  .66f,0,0,0,0, 0,.72f,0,0,0, 0,0,.80f,0,2, 0,0,0,1,0});
 AtlasPhotoSky(Context c){
  Bitmap b=null;
  try(InputStream in=c.getAssets().open("wallpaper-night.jpg")){
   BitmapFactory.Options opts=new BitmapFactory.Options();opts.inPreferredConfig=Bitmap.Config.ARGB_8888;
   b=BitmapFactory.decodeStream(in,null,opts);
  }catch(Exception e){android.util.Log.e("AtlasPhotoSky","Bundled scene could not load",e);}
  scene=b;
 }
 boolean ready(){return scene!=null&&!scene.isRecycled();}
 void release(){if(ready())scene.recycle();}
 private static float clamp(float v){return Math.max(0,Math.min(1,v));}
 private static float smooth(float a,float b,float v){float q=clamp((v-a)/(b-a));return q*q*(3-2*q);}
 private void meshFrame(Canvas c,float w,float h,float phase,ColorFilter filter,int alpha,boolean move){
  float sw=scene.getWidth(),sh=scene.getHeight(),scale=Math.max(w/sw,h/sh);
  float width=sw*scale,height=sh*scale,left=(w-width)/2,top=(h-height)/2;
  p.setColorFilter(filter);p.setAlpha(alpha);
  int k=0;
  for(int j=0;j<=ROWS;j++){
   float v=j/(float)ROWS;
   for(int i=0;i<=COLS;i++){
    float u=i/(float)COLS,mask=AtlasCloudMotion.mask(u,v);
    float x=left+width*u,y=top+height*v;
    if(move){
     float drift=AtlasCloudMotion.drift(phase);
     x+=width*drift*mask*(.78f+.22f*(float)Math.sin(v*7+1));
     y+=height*drift*.075f*mask;
    }
    mesh[k++]=x;mesh[k++]=y;
   }
  }
  c.drawBitmapMesh(scene,COLS,ROWS,mesh,0,null,0,p);
  p.setColorFilter(null);p.setAlpha(255);
 }
 private void photo(Canvas c,float w,float h,float seconds,ColorFilter filter,boolean move){
  if(!move){meshFrame(c,w,h,.5f,filter,255,false);return;}
  float a=AtlasCloudMotion.phase(seconds,0),b=AtlasCloudMotion.phase(seconds,.5f);
  float wa=AtlasCloudMotion.mix(a),wb=AtlasCloudMotion.mix(b);
  // Cross-fade two offset passes so the incoming clouds never jump at a loop boundary.
  meshFrame(c,w,h,a,filter,255,true);
  meshFrame(c,w,h,b,filter,Math.round(255*wb/(wa+wb)),true);
 }
 private void clearSky(Canvas c,float w,float h,boolean day,boolean partial,float t){
  // The illustrated sky is composited over the photo, with a feathered horizon.
  int a=day?0xff2577b5:0xff06142b,b=day?0xff8fc4de:0xff3b5874;
  p.setShader(new LinearGradient(0,0,0,h*.67f,new int[]{a,b,b&0x00ffffff},new float[]{0,.82f,1},Shader.TileMode.CLAMP));
  p.setAlpha(partial?155:255);c.drawRect(0,0,w,h*.67f,p);p.setAlpha(255);p.setShader(null);
  if(day){float x=w*.77f,y=h*.15f,r=w*.22f;
   p.setShader(new RadialGradient(x,y,r,new int[]{0xcffff4d2,0x48fff4d2,0x00fff4d2},null,Shader.TileMode.CLAMP));
   c.drawCircle(x,y,r,p);p.setShader(null);p.setColor(0xfffff6d9);c.drawCircle(x,y,w*.052f,p);
  }else if(!partial){
   for(int i=0;i<70;i++){float x=((i*173+29)%997)/997f*w,y=((i*263+17)%997)/997f*h*.53f;
    int alpha=(int)(105+70*Math.sin(t*.11+i)*Math.sin(t*.11+i));p.setColor(Color.argb(alpha,223,237,255));c.drawCircle(x,y,Math.max(.7f,w*.0011f),p);
   }
   p.setColor(0xffe7eff9);c.drawCircle(w*.77f,h*.145f,w*.044f,p);
  }
 }
 private void daylightFrame(Canvas c,float w,float h,float phase,boolean storm,int alpha){
  int sw=scene.getWidth(),sh=scene.getHeight();
  float drift=AtlasCloudMotion.drift(phase)*w;
  Rect src=new Rect(0,(int)(sh*.25f),sw,(int)(sh*.675f));
  RectF dst=new RectF(-w*.18f+drift,0,w*1.18f+drift,h*.66f);
  p.setColorFilter(storm?stormDay:daytime);p.setAlpha(alpha);
  c.drawBitmap(scene,src,dst,p);p.setColorFilter(null);p.setAlpha(255);
 }
 private void daylightSky(Canvas c,float w,float h,float t,boolean storm){
  float a=AtlasCloudMotion.phase(t,0),b=AtlasCloudMotion.phase(t,.5f),wa=AtlasCloudMotion.mix(a),wb=AtlasCloudMotion.mix(b);
  c.saveLayer(0,0,w,h*.66f,null);
  c.clipRect(0,0,w,h*.66f);
  daylightFrame(c,w,h,a,storm,255);
  daylightFrame(c,w,h,b,storm,Math.round(255*wb/(wa+wb)));
  p.setXfermode(new PorterDuffXfermode(PorterDuff.Mode.DST_IN));
  p.setShader(new LinearGradient(0,0,0,h*.66f,new int[]{0xffffffff,0xffffffff,0x00ffffff},new float[]{0,.86f,1},Shader.TileMode.CLAMP));
  c.drawRect(0,0,w,h*.66f,p);p.setShader(null);p.setXfermode(null);c.restore();
 }
 void draw(Canvas c,float w,float h,boolean day,int code,float t){
  if(!ready())return;
  boolean storm=code>=51, fog=code==45||code==48;
  photo(c,w,h,t,day?groundDay:storm?stormNight:null,!day&&code!=0);
  if(day)daylightSky(c,w,h,t,storm);
  if(code==0||code==1)clearSky(c,w,h,day,code==1,t);
  if(fog){p.setShader(new LinearGradient(0,h*.32f,0,h*.94f,new int[]{0x007e98b0,0x987e98b0,0x387e98b0},null,Shader.TileMode.CLAMP));c.drawRect(0,h*.32f,w,h*.94f,p);p.setShader(null);}
  if(storm&&!day){
   p.setShader(new RadialGradient(w*.82f,h*.145f,w*.38f,new int[]{0x990b1b2d,0x480b1b2d,0x000b1b2d},null,Shader.TileMode.CLAMP));c.drawCircle(w*.82f,h*.145f,w*.38f,p);p.setShader(null);
  }
  if(code>=95&&((int)(t*15)%211==3||(int)(t*15)%211==6)){p.setColor(0x33d5edff);c.drawRect(0,0,w,h*.75f,p);}
 }
}
