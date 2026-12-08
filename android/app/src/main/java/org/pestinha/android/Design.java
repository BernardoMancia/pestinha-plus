package org.pestinha.android;

import android.app.Activity;
import android.content.*;
import android.content.res.ColorStateList;
import android.graphics.*;
import android.graphics.drawable.*;
import android.os.Build;
import android.view.*;
import android.widget.*;

final class Design {
    static final int BG=Color.rgb(16,21,18),CARD=Color.rgb(23,30,25),RAISED=Color.rgb(31,42,34),BORDER=Color.rgb(48,66,53),ACCENT=Color.rgb(99,229,111),TEXT=Color.rgb(238,246,239),MUTED=Color.rgb(160,179,164);
    static final int LIGHT_BG=Color.rgb(242,247,244),LIGHT_CARD=Color.rgb(255,255,255),LIGHT_RAISED=Color.rgb(228,238,231),LIGHT_BORDER=Color.rgb(191,208,197),LIGHT_ACCENT=Color.rgb(32,148,62),LIGHT_TEXT=Color.rgb(22,33,25),LIGHT_MUTED=Color.rgb(86,109,93);

    static boolean isLight(Context c){return c!=null&&"light".equals(c.getSharedPreferences("pet",0).getString("theme","dark"));}
    static void toggleTheme(Context c){boolean next=!isLight(c);c.getSharedPreferences("pet",0).edit().putString("theme",next?"light":"dark").apply();}
    static int bg(Context c){return isLight(c)?LIGHT_BG:BG;}
    static int cardColor(Context c){return isLight(c)?LIGHT_CARD:CARD;}
    static int raised(Context c){return isLight(c)?LIGHT_RAISED:RAISED;}
    static int border(Context c){return isLight(c)?LIGHT_BORDER:BORDER;}
    static int accent(Context c){return isLight(c)?LIGHT_ACCENT:ACCENT;}
    static int textColor(Context c){return isLight(c)?LIGHT_TEXT:TEXT;}
    static int muted(Context c){return isLight(c)?LIGHT_MUTED:MUTED;}

    static int dp(Context c,float value){return Math.round(value*c.getResources().getDisplayMetrics().density);}
    static GradientDrawable shape(Context c,int color,float radius,int stroke){GradientDrawable d=new GradientDrawable();d.setColor(color);d.setCornerRadius(dp(c,radius));if(stroke!=0)d.setStroke(dp(c,1),stroke);return d;}
    static Drawable touch(Context c,int color,int stroke){return new RippleDrawable(ColorStateList.valueOf(Color.argb(45,99,229,111)),shape(c,color,16,stroke),shape(c,Color.WHITE,16,0));}
    static TextView text(Context c,String title,int size,int color){TextView v=new TextView(c);v.setText(title);v.setTextSize(size);v.setTextColor(color==TEXT?textColor(c):color==MUTED?muted(c):color==ACCENT?accent(c):color);v.setLineSpacing(dp(c,2),1);return v;}
    static LinearLayout column(Context c){LinearLayout v=new LinearLayout(c);v.setOrientation(LinearLayout.VERTICAL);return v;}
    static LinearLayout card(Context c,LinearLayout parent){LinearLayout v=column(c);v.setBackground(shape(c,cardColor(c),24,border(c)));v.setPadding(dp(c,18),dp(c,18),dp(c,18),dp(c,18));LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);p.bottomMargin=dp(c,14);parent.addView(v,p);return v;}
    static void label(LinearLayout parent,String text){TextView v=text(parent.getContext(),text,13,MUTED);v.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));v.setLetterSpacing(.06f);v.setPadding(0,0,0,dp(parent.getContext(),12));parent.addView(v);}
    static Button button(LinearLayout parent,String label,String style,Runnable action){Context c=parent.getContext();Button b=new Button(c);b.setText(label);b.setTag(style);LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);p.topMargin=dp(c,6);parent.addView(b,p);styleButton(b);b.setOnClickListener(v->action.run());return b;}
    static Button iconButton(LinearLayout parent,String iconKind,String label,String style,Runnable action){
        Button b=button(parent,label,style,action);
        applyButtonIcon(b,iconKind);
        return b;
    }
    static void applyButtonIcon(Button b,String iconKind){
        if(b==null||iconKind==null||iconKind.isEmpty())return;
        Context c=b.getContext();
        String style=String.valueOf(b.getTag());
        boolean primary=style.equals("primary"),danger=style.equals("danger");
        int col=primary?(isLight(c)?Color.WHITE:BG):danger?Color.rgb(220,75,65):accent(c);
        Drawable d=ActionIcon.drawable(c,iconKind,20,col);
        b.setCompoundDrawablesWithIntrinsicBounds(d,null,null,null);
        b.setCompoundDrawablePadding(dp(c,10));
        b.setGravity(Gravity.CENTER_VERTICAL|Gravity.START);
        b.setTag(R.id.widget_title,iconKind);
    }
    static LinearLayout fold(Activity activity,LinearLayout parent,String key,String title,String subtitle,boolean initiallyOpen){
        return fold(activity,parent,key,null,title,subtitle,initiallyOpen);
    }
    static LinearLayout fold(Activity activity,LinearLayout parent,String key,String iconKind,String title,String subtitle,boolean initiallyOpen){
        LinearLayout card=card(activity,parent);
        LinearLayout heading=new LinearLayout(activity);
        heading.setOrientation(LinearLayout.HORIZONTAL);
        heading.setGravity(Gravity.CENTER_VERTICAL);
        heading.setTag("category:"+key);heading.setFocusable(true);heading.setClickable(true);heading.setMinimumHeight(dp(activity,56));
        if(iconKind!=null&&!iconKind.isEmpty()){
            ActionIcon ic=new ActionIcon(activity,iconKind);
            LinearLayout.LayoutParams ip=new LinearLayout.LayoutParams(dp(activity,24),dp(activity,24));
            ip.rightMargin=dp(activity,12);
            heading.addView(ic,ip);
        }
        LinearLayout textCol=column(activity);
        TextView label=text(activity,"",18,TEXT);textCol.addView(label);
        TextView detail=text(activity,subtitle,13,MUTED);detail.setPadding(0,dp(activity,4),0,dp(activity,8));textCol.addView(detail);
        heading.addView(textCol,new LinearLayout.LayoutParams(0,-2,1));
        card.addView(heading);
        LinearLayout body=column(activity);body.setTag("body:"+key);card.addView(body);
        String pref=activity.getClass().getSimpleName()+"/"+key;
        SharedPreferences saved=activity.getSharedPreferences("ui_sections",0);
        Runnable sync=()->{boolean open=body.getVisibility()==View.VISIBLE;label.setText(title+(open?"   −":"   +"));heading.setContentDescription(title+". "+subtitle+(open?". Expandido. Toque para recolher.":". Recolhido. Toque para expandir."));};
        body.setVisibility(saved.getBoolean(pref,initiallyOpen)?View.VISIBLE:View.GONE);sync.run();
        heading.setOnClickListener(v->{boolean open=body.getVisibility()!=View.VISIBLE;body.setVisibility(open?View.VISIBLE:View.GONE);saved.edit().putBoolean(pref,open).apply();sync.run();});return body;
    }
    static void reveal(LinearLayout body){if(body.getVisibility()!=View.VISIBLE)((ViewGroup)body.getParent()).getChildAt(0).performClick();}
    static void styleButton(Button b){
        Context c=b.getContext();String style=String.valueOf(b.getTag());boolean primary=style.equals("primary"),danger=style.equals("danger");
        b.setAllCaps(false);b.setTextSize(15);b.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));
        b.setTextColor(primary?(isLight(c)?Color.WHITE:BG):danger?Color.rgb(220,75,65):textColor(c));
        b.setBackground(touch(c,primary?accent(c):raised(c),primary?0:border(c)));
        b.setMinHeight(dp(c,50));b.setMinimumHeight(dp(c,50));
        b.setPadding(dp(c,14),dp(c,10),dp(c,14),dp(c,10));b.setStateListAnimator(null);
        Object ik=b.getTag(R.id.widget_title);
        if(ik instanceof String&&!((String)ik).isEmpty())applyButtonIcon(b,(String)ik);
    }
    static void styleTree(View view){
        Context c=view.getContext();
        if(view instanceof CheckBox){CheckBox b=(CheckBox)view;b.setTextColor(textColor(c));b.setButtonTintList(ColorStateList.valueOf(accent(c)));b.setMinHeight(dp(c,48));b.setPadding(0,dp(c,8),0,dp(c,8));}
        else if(view instanceof Button){styleButton((Button)view);if(view.getLayoutParams() instanceof ViewGroup.MarginLayoutParams){ViewGroup.MarginLayoutParams lp=(ViewGroup.MarginLayoutParams)view.getLayoutParams();lp.topMargin=Math.max(lp.topMargin,dp(c,6));view.setLayoutParams(lp);}}
        else if(view instanceof EditText){EditText e=(EditText)view;e.setTextColor(textColor(c));e.setHintTextColor(muted(c));e.setBackgroundTintList(ColorStateList.valueOf(accent(c)));e.setPadding(dp(c,8),dp(c,12),dp(c,8),dp(c,12));}
        else if(view instanceof SeekBar){((SeekBar)view).setProgressTintList(ColorStateList.valueOf(accent(c)));((SeekBar)view).setThumbTintList(ColorStateList.valueOf(accent(c)));}
        if(view instanceof ViewGroup){ViewGroup g=(ViewGroup)view;for(int i=0;i<g.getChildCount();i++)styleTree(g.getChildAt(i));}
    }
    @SuppressWarnings("deprecation")
    static void install(Activity activity,View root){
        int bgCol=bg(activity);
        boolean light=isLight(activity);
        Window win=activity.getWindow();
        if(Build.VERSION.SDK_INT<35){win.setStatusBarColor(bgCol);win.setNavigationBarColor(bgCol);}
        if(Build.VERSION.SDK_INT>=30){
            WindowInsetsController ctrl=win.getInsetsController();
            if(ctrl!=null){
                int mask=WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS|WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
                ctrl.setSystemBarsAppearance(light?mask:0,mask);
            }
        } else if(Build.VERSION.SDK_INT>=23){
            View dec=win.getDecorView();
            int vis=dec.getSystemUiVisibility();
            if(light)vis|=View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR;
            else vis&=~View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR;
            dec.setSystemUiVisibility(vis);
        }
        root.setBackgroundColor(bgCol);styleTree(root);
        root.setOnApplyWindowInsetsListener((v,insets)->{
            if(Build.VERSION.SDK_INT>=30){
                Insets sb=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout()|WindowInsets.Type.ime());
                v.setPadding(sb.left,sb.top,sb.right,sb.bottom);
                return WindowInsets.CONSUMED;
            }
            v.setPadding(insets.getSystemWindowInsetLeft(),insets.getSystemWindowInsetTop(),insets.getSystemWindowInsetRight(),insets.getSystemWindowInsetBottom());
            return insets.consumeSystemWindowInsets();
        });
        root.requestApplyInsets();
    }
}
