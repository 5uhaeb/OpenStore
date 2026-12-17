"""Opt-in reviewed keyboard-to-touch profiles. No automatic key guessing."""
import re

def normalize_controls(rows):
    if rows is None:
        return []
    if not isinstance(rows, list) or not 1 <= len(rows) <= 3:
        raise ValueError("Touch controls require 1–3 rows")
    result=[]
    keys=set()
    for row in rows:
        if not isinstance(row,list) or not 1 <= len(row) <= 4:
            raise ValueError("Touch control rows require 1–4 buttons")
        out=[]
        for button in row:
            if not isinstance(button,dict) or not {"label","key"} <= set(button) <= {"label","key","repeat"}:
                raise ValueError("Touch button requires label and key")
            label,key=button["label"],button["key"]
            if not isinstance(label,str) or not re.fullmatch(r"[A-Za-z0-9 +/_-]{1,18}",label):
                raise ValueError("Invalid touch button label")
            if not isinstance(key,str) or not re.fullmatch(r"[A-Z0-9]|DPAD_UP|DPAD_DOWN|DPAD_LEFT|DPAD_RIGHT|SPACE|ENTER|ESCAPE|TAB",key):
                raise ValueError("Unsupported keyboard control")
            if key in keys:
                raise ValueError("Duplicate touch key")
            keys.add(key)
            if "repeat" in button and type(button["repeat"]) is not bool:
                raise ValueError("repeat must be boolean")
            out.append({"label":label,"key":key,**({"repeat":button["repeat"]} if "repeat" in button else {})})
        result.append(out)
    return result

def java_controls(rows):
    return "\n".join("        controls.addRow(new String[]{"+",".join('"'+b["label"]+'"' for b in row)+"},new int[]{"+",".join("android.view.KeyEvent.KEYCODE_"+b["key"] for b in row)+"},new boolean[]{"+",".join(str(b.get("repeat",False)).lower() for b in row)+"});" for row in normalize_controls(rows))

JAVA = r"""package APP_PACKAGE;
import android.app.Activity;
import android.os.SystemClock;
import android.os.Handler;
import android.os.Looper;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.webkit.WebView;
import android.widget.Button;
import android.widget.LinearLayout;
import java.util.HashMap;
import java.util.ArrayList;

final class TouchControls {
    private final Activity activity;
    private final WebView web;
    private final LinearLayout panel;
    private final HashMap<Integer,Long> held=new HashMap<>();
    private final Handler handler=new Handler(Looper.getMainLooper());
    private final HashMap<Integer,Runnable> repeats=new HashMap<>();
    private final HashMap<Integer,Button> buttons=new HashMap<>();
    TouchControls(Activity activity, WebView web, LinearLayout root) {
        this.activity=activity; this.web=web;
        panel=new LinearLayout(activity);
        panel.setOrientation(LinearLayout.VERTICAL);
        root.addView(panel,new LinearLayout.LayoutParams(-1,-2));
    }
    void addRow(String[] labels,int[] keys,boolean[] repeat) {
        LinearLayout row=new LinearLayout(activity);
        for(int i=0;i<keys.length;i++) {
            final int key=keys[i];
            final boolean autoRepeat=repeat[i];
            Button button=new Button(activity);
            button.setText(labels[i]);
            button.setContentDescription(labels[i]);buttons.put(key,button);
            button.setTextSize(12);
            button.setAllCaps(false);
            button.setFocusable(false);
            button.setMinWidth(0);
            button.setMinimumWidth(0);
            button.setPadding(2,0,2,0);
            button.setOnTouchListener(new View.OnTouchListener() { private int pointer=-1; public boolean onTouch(View v,MotionEvent event) {
                int action=event.getActionMasked();
                if(action==MotionEvent.ACTION_DOWN) {
                    pointer=event.getPointerId(event.getActionIndex()); v.setPressed(true); send(key,true); if(autoRepeat) startRepeat(key); return true;
                }
                if(action==MotionEvent.ACTION_UP || action==MotionEvent.ACTION_CANCEL || (action==MotionEvent.ACTION_POINTER_UP && event.getPointerId(event.getActionIndex())==pointer) || (action==MotionEvent.ACTION_MOVE && pointer>=0 && event.findPointerIndex(pointer)<0)) {
                    pointer=-1; v.setPressed(false); send(key,false); return true;
                }
                return true;
            }});
            button.setOnClickListener(new View.OnClickListener() { public void onClick(View v) {send(key,true);send(key,false);} });
            row.addView(button,new LinearLayout.LayoutParams(0,-2,1));
        }
        panel.addView(row,new LinearLayout.LayoutParams(-1,-2));
    }
    private void startRepeat(final int key) {
        if(repeats.containsKey(key))return;
        Runnable repeat=new Runnable(){int count=1;public void run(){Long start=held.get(key);if(start==null)return;web.dispatchKeyEvent(new KeyEvent(start,SystemClock.uptimeMillis(),KeyEvent.ACTION_DOWN,key,count++));handler.postDelayed(this,80);}};
        repeats.put(key,repeat);handler.postDelayed(repeat,400);
    }
    private void send(int key,boolean down) {
        long now=SystemClock.uptimeMillis();
        if(down) {
            if(held.containsKey(key)) return;
            held.put(key,now);
            web.requestFocus();
            web.dispatchKeyEvent(new KeyEvent(now,now,KeyEvent.ACTION_DOWN,key,0));
        } else {
            Runnable repeat=repeats.remove(key);if(repeat!=null)handler.removeCallbacks(repeat);
            Button b=buttons.get(key);if(b!=null)b.setPressed(false);
            Long start=held.remove(key);
            if(start!=null) web.dispatchKeyEvent(new KeyEvent(start,now,KeyEvent.ACTION_UP,key,0));
        }
    }
    void releaseAll() {
        for(Integer key:new ArrayList<>(held.keySet())) send(key,false);
    }
}
"""
