import com.havaatlas.pro.PrecipAlertLogic;
public class PrecipAlertLogicTest {
 static void check(boolean x){if(!x)throw new AssertionError();}
 public static void main(String[] args){
  long now=90000;
  long[] end={89100,90000,90900,91800,92700,93600,94500,95400,96300};
  double[] zero=new double[9],snow=zero.clone(),rain=zero.clone(),showers=zero.clone();
  snow[6]=.12;
  var a=PrecipAlertLogic.find(now,end,snow,rain,showers);
  check(a!=null&&a.kind.equals("Kar yağışı")&&a.start==93600);
  snow[6]=0;rain[6]=.3;
  a=PrecipAlertLogic.find(now,end,snow,rain,showers);
  check(a!=null&&a.kind.equals("Yağmur")&&a.start==93600);
  rain[6]=0;showers[6]=.2;
  check(PrecipAlertLogic.find(now,end,snow,rain,showers)!=null);
  showers[6]=0;check(PrecipAlertLogic.find(now,end,snow,rain,showers)==null);
  java.util.Arrays.fill(rain,.2);check(PrecipAlertLogic.find(now,end,snow,rain,showers)==null);
  java.util.Arrays.fill(rain,0);rain[5]=Double.NaN;rain[6]=.2;
  check(PrecipAlertLogic.find(now,end,snow,rain,showers)==null);
  check(PrecipAlertLogic.duplicate("Yağmur",93600,"Yağmur",93900,now-600,now));
  check(!PrecipAlertLogic.duplicate("Kar yağışı",93600,"Yağmur",93900,now-600,now));
  System.out.println("PASS: one-hour onset, phase, no ongoing or missing-data alert, duplicate suppression");
 }
}
