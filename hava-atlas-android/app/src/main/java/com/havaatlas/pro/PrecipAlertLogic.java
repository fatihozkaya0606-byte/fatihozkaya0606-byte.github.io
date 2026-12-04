package com.havaatlas.pro;
public final class PrecipAlertLogic {
 public static final class Alert {
  public final String kind; public final long start;
  Alert(String kind,long start){this.kind=kind;this.start=start;}
 }
 private static int kind(double snow,double rain,double showers){
  if(!Double.isFinite(snow)||!Double.isFinite(rain)||!Double.isFinite(showers)||snow<0||rain<0||showers<0)return -1;
  if(snow>=.05)return 2;
  if(rain+showers>=.1)return 1;
  return 0;
 }
 public static Alert find(long now,long[] end,double[] snow,double[] rain,double[] showers){
  if(end.length!=snow.length||end.length!=rain.length||end.length!=showers.length)return null;
  for(int i=1;i<end.length;i++){
   long start=end[i]-900;
   if(start<now||start>now+4500||end[i]-end[i-1]!=900)continue;
   int k=kind(snow[i],rain[i],showers[i]),p=kind(snow[i-1],rain[i-1],showers[i-1]);
   if(k>0&&p>=0&&p!=k)return new Alert(k==2?"Kar yağışı":"Yağmur",start);
  }
  return null;
 }
 public static boolean duplicate(String kind,long start,String prior,long priorStart,long priorSent,long now){
  return kind.equals(prior)&&Math.abs(start-priorStart)<=5400&&now-priorSent>=0&&now-priorSent<10800;
 }
}
