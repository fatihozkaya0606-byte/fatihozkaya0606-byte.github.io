import com.havaatlas.pro.AtlasCloudMotion;
public class AtlasCloudMotionTest {
 static void require(boolean ok){if(!ok)throw new AssertionError("Cloud motion regression");}
 public static void main(String[] args){
  float a=AtlasCloudMotion.phase(2,0),b=AtlasCloudMotion.phase(5,0);
  float m=AtlasCloudMotion.mask(.35f,.30f);
  require(m>.95f);
  require((AtlasCloudMotion.drift(b)-AtlasCloudMotion.drift(a))*m*1080>40);
  require(AtlasCloudMotion.mask(.775f,.145f)==0);
  require(AtlasCloudMotion.mask(.35f,.70f)==0);
  require(AtlasCloudMotion.mask(0,.3f)==0);
  require(AtlasCloudMotion.mix(0)==0&&AtlasCloudMotion.mix(1)==0);
  for(int i=0;i<140;i++){float t=i/10f,p=AtlasCloudMotion.phase(t,0),q=AtlasCloudMotion.phase(t,.5f);
   require(Math.abs(AtlasCloudMotion.mix(p)+AtlasCloudMotion.mix(q)-1)<.0001f);}
  System.out.println("PASS: visible directional drift, fixed moon and mountains, smooth loop weights");
 }
}
