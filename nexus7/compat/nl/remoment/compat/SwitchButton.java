package nl.remoment.compat;

import android.content.Context;
import android.util.AttributeSet;
import android.view.View;
import android.widget.Button;

/** A settings button that wires itself by its android:tag ("remoment" or "adb"), so no B&O code needs changing. */
public class SwitchButton extends Button implements View.OnClickListener {
    public SwitchButton(Context c, AttributeSet a) {
        super(c, a);
        setOnClickListener(this);
    }

    public SwitchButton(Context c, AttributeSet a, int style) {
        super(c, a, style);
        setOnClickListener(this);
    }

    @Override
    public void onClick(View v) {
        Object tag = getTag();
        if ("remoment".equals(tag)) HomeSwitch.switchToRemoment(getContext());
        else if ("adb".equals(tag)) HomeSwitch.developerOptions(getContext());
    }
}
