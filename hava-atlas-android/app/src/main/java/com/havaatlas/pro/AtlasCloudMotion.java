package com.havaatlas.pro;
/** Decorative cloud motion only; independent of meteorological observation. */
public final class AtlasCloudMotion {
 private AtlasCloudMotion(){}
 public static float phase(float seconds,float offset){
  float p=seconds/20f+offset;return p-(float)Math.floor(p);
 }
 public static float drift(float phase){return (phase-.5f)*.32f;}
 public static float mix(float phase){
  float t=1-Math.abs(2*phase-1);return t*t*(3-2*t);
 }
 public static float smooth(float a,float b,float v){float q=Math.max(0,Math.min(1,(v-a)/(b-a)));return q*q*(3-2*q);}
 public static float mask(float u,float v){
  float sky=1-smooth(.48f,.655f,v),edge=smooth(0,.18f,u)*(1-smooth(.82f,1,u));
  float moon=(float)Math.hypot((u-.775f)*1.8f,v-.145f);
  return smooth(.10f,.25f,moon)*sky*edge;
 }
}
