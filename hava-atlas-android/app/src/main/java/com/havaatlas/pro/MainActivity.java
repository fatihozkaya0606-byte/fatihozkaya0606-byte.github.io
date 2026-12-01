package com.havaatlas.pro;
import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Bundle;
import android.util.Base64;
import android.webkit.*;
import android.widget.Toast;
import android.view.WindowInsets;
import androidx.core.content.FileProvider;
import androidx.webkit.WebViewAssetLoader;
import java.io.*;
public class MainActivity extends Activity {
 private WebView web;
 private GeolocationPermissions.Callback locationCallback;
 private String locationOrigin;
 private static final String ORIGIN="https://appassets.androidplatform.net";
 @Override public void onCreate(Bundle state){
 super.onCreate(state);
 getWindow().setStatusBarColor(0xff07162c); getWindow().setNavigationBarColor(0xff07162c);
 web=new WebView(this);web.setBackgroundColor(0xff07162c);
 android.widget.FrameLayout root=new android.widget.FrameLayout(this);
 root.setBackgroundColor(0xff07162c);
 root.addView(web,new android.widget.FrameLayout.LayoutParams(-1,-1));
 if(android.os.Build.VERSION.SDK_INT>=30){
  getWindow().setDecorFitsSystemWindows(false);
  root.setOnApplyWindowInsetsListener((v,insets)->{
   android.graphics.Insets i=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout());
   v.setPadding(i.left,i.top,i.right,i.bottom);
   return WindowInsets.CONSUMED;
  });
 }
 setContentView(root);
 root.requestApplyInsets();
 WebViewAssetLoader loader=new WebViewAssetLoader.Builder().addPathHandler("/assets/",new WebViewAssetLoader.AssetsPathHandler(this)).build();
 WebSettings settings=web.getSettings();settings.setJavaScriptEnabled(true);settings.setDomStorageEnabled(true);settings.setGeolocationEnabled(true);settings.setAllowFileAccess(false);settings.setAllowContentAccess(false);settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
 web.setWebViewClient(new WebViewClient(){
 @Override public WebResourceResponse shouldInterceptRequest(WebView v,WebResourceRequest r){return loader.shouldInterceptRequest(r.getUrl());}
 @Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest r){Uri u=r.getUrl();if("appassets.androidplatform.net".equals(u.getHost())&&"https".equals(u.getScheme()))return false;if(r.isForMainFrame()&&"https".equals(u.getScheme()))try{startActivity(new Intent(Intent.ACTION_VIEW,u));}catch(Exception ignored){}return true;}
 });
 web.setWebChromeClient(new WebChromeClient(){@Override public void onGeolocationPermissionsShowPrompt(String origin,GeolocationPermissions.Callback cb){if(!ORIGIN.equals(origin)&&!(ORIGIN+"/").equals(origin)){cb.invoke(origin,false,false);return;}if(checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION)==PackageManager.PERMISSION_GRANTED){cb.invoke(origin,true,false);return;}locationCallback=cb;locationOrigin=origin;requestPermissions(new String[]{Manifest.permission.ACCESS_FINE_LOCATION,Manifest.permission.ACCESS_COARSE_LOCATION},24);}});
 web.addJavascriptInterface(new ShareBridge(),"AndroidShare");
 web.loadUrl(ORIGIN+"/assets/index.html");
 }
 @Override public void onRequestPermissionsResult(int req,String[] p,int[] results){super.onRequestPermissionsResult(req,p,results);if(req==24&&locationCallback!=null){locationCallback.invoke(locationOrigin,checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION)==PackageManager.PERMISSION_GRANTED,false);locationCallback=null;}}
 public class ShareBridge {
 @JavascriptInterface public void sharePng(String data){if(data==null||!data.startsWith("data:image/png;base64,")||data.length()>16000000)return;runOnUiThread(()->{try{File dir=new File(getCacheDir(),"shared");if(!dir.exists()&&!dir.mkdirs())throw new IOException("Dizin oluşturulamadı");File f=new File(dir,"hava-atlas-pro.png");try(FileOutputStream out=new FileOutputStream(f)){out.write(Base64.decode(data.substring(data.indexOf(',')+1),Base64.DEFAULT));}Uri uri=FileProvider.getUriForFile(MainActivity.this,getPackageName()+".files",f);Intent send=new Intent(Intent.ACTION_SEND);send.setType("image/png");send.putExtra(Intent.EXTRA_STREAM,uri);send.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);send.setClipData(android.content.ClipData.newRawUri("Hava Atlas Pro",uri));startActivity(Intent.createChooser(send,"Tahmin görselini paylaş"));}catch(Exception e){Toast.makeText(MainActivity.this,"Paylaşım başarısız",Toast.LENGTH_LONG).show();}});}
 }
 @Override protected void onResume(){super.onResume();if(web!=null){web.onResume();web.evaluateJavascript("if(typeof checkModelUpdates==='function')checkModelUpdates()",null);}}
 @Override protected void onPause(){if(web!=null)web.onPause();super.onPause();}
 @Override public void onDestroy(){if(web!=null){web.removeJavascriptInterface("AndroidShare");web.destroy();}super.onDestroy();}
}
