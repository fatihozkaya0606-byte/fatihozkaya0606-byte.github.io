package com.havaatlas.pro;

/** Periodic procedural sky texture. No network, no per-frame texture generation. */
public final class AtlasSkyTexture {
 private AtlasSkyTexture(){}
 static double clamp(double x){return Math.max(0,Math.min(1,x));}
 static double smooth(double a,double b,double x){double t=clamp((x-a)/(b-a));return t*t*(3-2*t);}
 private static double hash(int x,int y,int seed){
  int n=x*374761393+y*668265263+seed*1442695041;
  n=(n^(n>>>13))*1274126177;n^=n>>>16;
  return (n&0x7fffffff)/2147483647.0;
 }
 static double noise(double x,double y,int period,int seed){
  double xx=x*period,yy=y*period;int ix=(int)Math.floor(xx),iy=(int)Math.floor(yy);
  double u=xx-ix,v=yy-iy;u=u*u*(3-2*u);v=v*v*(3-2*v);
  int a=Math.floorMod(ix,period),b=Math.floorMod(ix+1,period);
  double p=hash(a,iy,seed)*(1-u)+hash(b,iy,seed)*u;
  double q=hash(a,iy+1,seed)*(1-u)+hash(b,iy+1,seed)*u;
  return p*(1-v)+q*v;
 }
 static double field(double x,double y,int seed){
  double v=0,weight=.54;
  for(int k=0;k<6;k++){v+=weight*noise(x,y,4<<k,seed+19*k);weight*=.5;}
  return v;
 }
 static int channel(double v){return (int)Math.round(Math.max(0,Math.min(255,v)));}
 public static int[] cloud(int w,int h,int seed,boolean day,double cover,boolean near){
  int[] out=new int[w*h];double threshold=.78-.39*clamp(cover),scale=near?.72:1.15;
  for(int y=0;y<h;y++){
   double fy=y/(double)Math.max(1,h-1),fade=smooth(0,.10,fy)*(1-smooth(.67,1,fy));
   for(int x=0;x<w;x++){
    double fx=x/(double)w,warp=(noise(fx,fy*.8,8,seed+500)-.5)*.10;
    double density=field(fx,fy*scale+warp,seed);
    double edge=smooth(threshold-.05,threshold+.11,density);
    double body=smooth(threshold+.01,threshold+.19,density);
    double light=clamp(.52+(density-field(fx-.003,fy*scale+warp-.018,seed))*4);
    double silver=smooth(.13,.65,light)*(1-body*.65);
    double shade=clamp(.34+.48*light+.15*silver-.20*body);
    int alpha=channel(255*edge*fade*(near?.87:.63));
    int r=channel(day?107+139*shade:28+100*shade),g=channel(day?131+112*shade:45+105*shade),b=channel(day?156+93*shade:68+111*shade);
    out[y*w+x]=(alpha<<24)|(r<<16)|(g<<8)|b;
   }
  }
  return out;
 }
}
