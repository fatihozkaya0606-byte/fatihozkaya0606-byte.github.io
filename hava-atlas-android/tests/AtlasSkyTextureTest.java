import com.havaatlas.pro.AtlasSkyTexture;
public class AtlasSkyTextureTest {
 static void require(boolean b){if(!b)throw new AssertionError("Sky texture regression");}
 static long opacity(int[] a){long sum=0;for(int p:a)sum+=(p>>>24);return sum;}
 public static void main(String[] args){
  int w=160,h=96;
  int[] light=AtlasSkyTexture.cloud(w,h,162,true,.32,false);
  int[] dense=AtlasSkyTexture.cloud(w,h,162,true,.93,false);
  int[] night=AtlasSkyTexture.cloud(w,h,162,false,.93,false);
  require(light.length==w*h);require(opacity(dense)>opacity(light)*2);
  require(java.util.Arrays.equals(dense,AtlasSkyTexture.cloud(w,h,162,true,.93,false)));
  require(!java.util.Arrays.equals(dense,night));
  java.util.Set<Integer> colors=new java.util.HashSet<>();for(int p:dense)colors.add(p);
  require(colors.size()>100);for(int x=0;x<w;x++){require(dense[x]>>>24==0);require(dense[(h-1)*w+x]>>>24==0);}
  System.out.println("PASS: weather-dependent coverage, textured color variation, deterministic tiles, feathered edges and day/night palettes");
 }
}
