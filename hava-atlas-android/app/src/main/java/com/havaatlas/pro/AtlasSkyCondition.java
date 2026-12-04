package com.havaatlas.pro;
public final class AtlasSkyCondition {
 private AtlasSkyCondition(){}
 public static int code(int wmo,double cover){
  if(wmo<0||wmo>3)return wmo;
  if(cover<=10)return 0;if(cover<=30)return 1;if(cover<80)return 2;return 3;
 }
 public static boolean moon(boolean day,int code){return !day&&code>=0&&code<=2;}
}
