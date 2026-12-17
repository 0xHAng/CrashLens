package edu.crashlens.split;
import android.app.Activity;
import android.os.Bundle;
import android.widget.*;
import android.view.*;
import android.graphics.Color;
import android.text.InputType;
import java.util.Locale;

/** A small bill splitter with a deliberately missing lower-bound check. */
public class MainActivity extends Activity {
    int people = 2;
    int ink = Color.parseColor("#153B39"), green = Color.parseColor("#05796A");
    LinearLayout page;
    int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    TextView label(String s, int size) {
        TextView t = new TextView(this);
        t.setText(s); t.setTextColor(ink); t.setTextSize(size);
        t.setPadding(0,dp(12),0,dp(6)); page.addView(t);
        return t;
    }
    Button button(String s) {
        Button b = new Button(this);
        b.setText(s); b.setTextColor(Color.WHITE); b.setBackgroundColor(green);
        return b;
    }
    public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setStatusBarColor(ink);
        page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(dp(24),dp(16),dp(24),dp(10));
        page.setBackgroundColor(Color.parseColor("#F1F8F6"));
        setContentView(page);
        label("SPLITBILL    /    01",14).setTextColor(green);
        label("Share a bill",32);
        label("Bill total  /  USD",16);
        EditText total = new EditText(this);
        total.setInputType(InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_FLAG_DECIMAL);
        total.setText("84.00"); total.setTextSize(24); page.addView(total);
        label("Number of people",16);
        LinearLayout row = new LinearLayout(this);
        page.addView(row);
        Button less = button("-"), more = button("+");
        TextView count = new TextView(this);
        count.setText("2"); count.setTextSize(24); count.setGravity(Gravity.CENTER);
        for (View v : new View[]{less,count,more})
            row.addView(v,new LinearLayout.LayoutParams(0,dp(48),1));
        label("Per person",16);
        TextView amount = label("$ —",30);
        Button split = button("Split bill"); page.addView(split);
        less.setOnClickListener(v -> count.setText(String.valueOf(--people)));
        more.setOnClickListener(v -> count.setText(String.valueOf(++people)));
        split.setOnClickListener(v -> {
            long cents;
            try { cents = Math.round(Double.parseDouble(total.getText().toString()) * 100); }
            catch (NumberFormatException ex) { total.setError("Enter a valid amount"); return; }
            long share = cents / people;
            amount.setText(String.format(Locale.US,"$ %.2f",share / 100.0));
        });
    }
}
