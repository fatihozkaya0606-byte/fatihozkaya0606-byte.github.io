import com.havaatlas.pro.AtlasSkyCondition;
public class AtlasSkyConditionTest {
 static void check(boolean b){if(!b)throw new AssertionError("sky condition");}
 public static void main(String[] args){
  check(AtlasSkyCondition.code(0,100)==3);
  check(AtlasSkyCondition.code(3,45)==2);
  check(AtlasSkyCondition.code(2,5)==0);
  check(AtlasSkyCondition.code(3,20)==1);
  for(int code:new int[]{45,48,51,61,71,85,95}){check(AtlasSkyCondition.code(code,0)==code);check(!AtlasSkyCondition.moon(false,code));}
  for(int code=0;code<=2;code++){check(AtlasSkyCondition.moon(false,code));check(!AtlasSkyCondition.moon(true,code));}
  check(!AtlasSkyCondition.moon(false,3));check(!AtlasSkyCondition.moon(false,-1));
  System.out.println("PASS ECMWF cloud classifications and moon rules");
 }
}
