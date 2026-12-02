package com.havaatlas.pro;
import android.app.Activity;
import android.os.Bundle;
import android.net.Uri;
import android.webkit.*;
import android.widget.*;
import android.view.View;
import android.graphics.Color;
public class WrfActivity extends Activity {
 private WebView source;
 private TextView address;
 private ProgressBar progress;
 static boolean isAllowed(Uri u){
  if(u==null||!"https".equalsIgnoreCase(u.getScheme())||u.getUserInfo()!=null||(u.getPort()!=-1&&u.getPort()!=443))return false;
  String h=u.getHost(),p=u.getPath();
  if(h==null||p==null)return false;
  if(h.equalsIgnoreCase("www.mgm.gov.tr")||h.equalsIgnoreCase("mgm.gov.tr"))return p.startsWith("/kurumici/")||p.startsWith("/FILES/");
  return h.equalsIgnoreCase("climaturk.com")||h.equalsIgnoreCase("www.climaturk.com");
 }
 @Override public void onCreate(Bundle state){
  super.onCreate(state);Uri u=getIntent().getData();if(!isAllowed(u)){finish();return;}
  getWindow().setStatusBarColor(0xff172342);getWindow().setNavigationBarColor(0xff172342);
  LinearLayout root=new LinearLayout(this);root.setOrientation(LinearLayout.VERTICAL);root.setBackgroundColor(Color.WHITE);
  LinearLayout bar=new LinearLayout(this);bar.setOrientation(LinearLayout.HORIZONTAL);bar.setBackgroundColor(0xff172342);
  Button back=new Button(this);back.setText("‹ Atlas");back.setOnClickListener(v->finish());bar.addView(back);
  address=new TextView(this);address.setTextColor(Color.WHITE);address.setTextSize(12);address.setText(u.getHost());address.setPadding(6,12,6,8);bar.addView(address,new LinearLayout.LayoutParams(0,-2,1));
  Button refresh=new Button(this);refresh.setText("↻");refresh.setOnClickListener(v->{if(source!=null)source.reload();});bar.addView(refresh);root.addView(bar);
  progress=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);progress.setMax(100);root.addView(progress,new LinearLayout.LayoutParams(-1,5));
  source=new WebView(this);WebSettings s=source.getSettings();s.setJavaScriptEnabled(true);s.setDomStorageEnabled(true);s.setAllowFileAccess(false);s.setAllowContentAccess(false);s.setGeolocationEnabled(false);s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);s.setSupportZoom(true);s.setBuiltInZoomControls(true);s.setDisplayZoomControls(false);s.setUseWideViewPort(true);s.setLoadWithOverviewMode(true);
  source.setWebViewClient(new WebViewClient(){
    @Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest r){return !r.isForMainFrame()?false:!isAllowed(r.getUrl());}
    @Override public void onPageFinished(WebView v,String url){Uri a=Uri.parse(url);address.setText(a.getHost());}
    @Override public void onReceivedError(WebView v,WebResourceRequest r,WebResourceError e){if(r.isForMainFrame())Toast.makeText(WrfActivity.this,"WRF kaynağı açılamadı. Bağlantıyı kontrol edin.",Toast.LENGTH_LONG).show();}
  });
  source.setWebChromeClient(new WebChromeClient(){@Override public void onProgressChanged(WebView v,int n){progress.setProgress(n);progress.setVisibility(n==100?View.GONE:View.VISIBLE);}});
  root.addView(source,new LinearLayout.LayoutParams(-1,0,1));setContentView(root);source.loadUrl(u.toString());
 }
 @Override public void onBackPressed(){if(source!=null&&source.canGoBack())source.goBack();else finish();}
 @Override protected void onDestroy(){if(source!=null){source.stopLoading();source.destroy();source=null;}super.onDestroy();}
}