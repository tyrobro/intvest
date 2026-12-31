"""Code templates for C++, Go and Java. Used by app.export."""

# ---------------------------------------------------------------- c++
CPP = '''@@HEADER@@
#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

using Series = std::vector<double>;
using Flags = std::vector<bool>;

constexpr double STOP_LOSS_PCT = @@STOP@@;  // percent beyond your entry price; 0 means none
constexpr const char* DIRECTION = "@@DIRECTION@@";  // "long" or "short"

struct Bars { Series open, high, low, close, volume; };
struct Macd { Series macd, signal, histogram; };
struct Signals { Flags entry, exit; };

const double NaN = std::nan("");

Series sma(const Series& x, size_t period) {
    Series out(x.size(), NaN);
    if (x.size() >= period) {
        for (size_t i = period - 1; i < x.size(); ++i) {
            double sum = 0.0;
            for (size_t j = i + 1 - period; j <= i; ++j) sum += x[j];
            out[i] = sum / static_cast<double>(period);
        }
    }
    return out;
}

// Exponential average that starts from the mean of the first `period` values.
Series seeded(const Series& x, size_t period, double alpha) {
    Series out(x.size(), NaN);
    std::vector<size_t> valid;
    for (size_t i = 0; i < x.size(); ++i) {
        if (!std::isnan(x[i])) valid.push_back(i);
    }
    if (valid.size() < period) return out;
    double value = 0.0;
    for (size_t k = 0; k < period; ++k) value += x[valid[k]];
    value /= static_cast<double>(period);
    out[valid[period - 1]] = value;
    for (size_t k = period; k < valid.size(); ++k) {
        value = (1.0 - alpha) * value + alpha * x[valid[k]];
        out[valid[k]] = value;
    }
    return out;
}

Series ema(const Series& x, size_t period) {
    return seeded(x, period, 2.0 / (static_cast<double>(period) + 1.0));
}

Series wilder(const Series& x, size_t period) {
    return seeded(x, period, 1.0 / static_cast<double>(period));
}

Series rsi(const Series& close, size_t period) {
    Series gains(close.size(), NaN), losses(close.size(), NaN);
    for (size_t i = 1; i < close.size(); ++i) {
        double change = close[i] - close[i - 1];
        if (!std::isnan(change)) {
            gains[i] = std::max(change, 0.0);
            losses[i] = std::max(-change, 0.0);
        }
    }
    Series gain = wilder(gains, period), loss = wilder(losses, period);
    Series out(close.size());
    for (size_t i = 0; i < close.size(); ++i) {
        double total = gain[i] + loss[i];
        out[i] = (total == 0.0) ? 50.0 : 100.0 * gain[i] / total;
    }
    return out;
}

Macd macd(const Series& close, size_t fast, size_t slow, size_t signal) {
    Series f = ema(close, fast), s = ema(close, slow);
    Series line(close.size());
    for (size_t i = 0; i < close.size(); ++i) line[i] = f[i] - s[i];
    Series signal_line = ema(line, signal);
    Series histogram(close.size());
    for (size_t i = 0; i < close.size(); ++i) histogram[i] = line[i] - signal_line[i];
    return Macd{line, signal_line, histogram};
}

Series atr(const Series& high, const Series& low, const Series& close, size_t period) {
    Series true_range(close.size(), NaN);  // the first bar has no previous close
    for (size_t i = 1; i < close.size(); ++i) {
        true_range[i] = std::max({high[i] - low[i], std::fabs(high[i] - close[i - 1]),
                                  std::fabs(low[i] - close[i - 1])});
    }
    return wilder(true_range, period);
}

Series constant(size_t n, double value) { return Series(n, value); }

// A comparison with a missing value (warm-up bars) is always false.
Flags gt(const Series& a, const Series& b) { Flags o(a.size()); for (size_t i = 0; i < a.size(); ++i) o[i] = a[i] > b[i]; return o; }
Flags lt(const Series& a, const Series& b) { Flags o(a.size()); for (size_t i = 0; i < a.size(); ++i) o[i] = a[i] < b[i]; return o; }
Flags ge(const Series& a, const Series& b) { Flags o(a.size()); for (size_t i = 0; i < a.size(); ++i) o[i] = a[i] >= b[i]; return o; }
Flags le(const Series& a, const Series& b) { Flags o(a.size()); for (size_t i = 0; i < a.size(); ++i) o[i] = a[i] <= b[i]; return o; }

Flags cross_above(const Series& a, const Series& b) {
    Flags o(a.size(), false);
    for (size_t i = 1; i < a.size(); ++i) o[i] = a[i] > b[i] && a[i - 1] <= b[i - 1];
    return o;
}

Flags cross_below(const Series& a, const Series& b) {
    Flags o(a.size(), false);
    for (size_t i = 1; i < a.size(); ++i) o[i] = a[i] < b[i] && a[i - 1] >= b[i - 1];
    return o;
}

Flags land(const std::vector<Flags>& conditions) {
    Flags o(conditions[0].size(), true);
    for (const Flags& c : conditions)
        for (size_t i = 0; i < o.size(); ++i) o[i] = o[i] && c[i];
    return o;
}

Flags lor(const std::vector<Flags>& conditions) {
    Flags o(conditions[0].size(), false);
    for (const Flags& c : conditions)
        for (size_t i = 0; i < o.size(); ++i) o[i] = o[i] || c[i];
    return o;
}

// Returns the entry and exit signals, one value per bar.
Signals signals(const Bars& bars) {
    const size_t n = bars.close.size();
    (void)n;
@@BODY@@
    return Signals{entry_signal, exit_signal};
}

static std::string trim(const std::string& text) {
    size_t a = text.find_first_not_of(" \\t\\r\\n");
    if (a == std::string::npos) return "";
    size_t b = text.find_last_not_of(" \\t\\r\\n");
    return text.substr(a, b - a + 1);
}

static std::vector<std::string> split(const std::string& text) {
    std::vector<std::string> parts;
    std::stringstream stream(text);
    std::string cell;
    while (std::getline(stream, cell, ',')) parts.push_back(trim(cell));
    return parts;
}

int main(int argc, char** argv) {
    if (argc != 2) {
        std::cerr << "Usage: @@STEM@@ prices.csv\\n";
        return 1;
    }
    std::ifstream file(argv[1]);
    if (!file) {
        std::cerr << "cannot read the file\\n";
        return 1;
    }
    std::string line;
    std::getline(file, line);
    std::vector<std::string> head = split(line);
    for (std::string& h : head) std::transform(h.begin(), h.end(), h.begin(), ::tolower);
    auto at = [&](const std::string& name) -> size_t {
        auto it = std::find(head.begin(), head.end(), name);
        if (it == head.end()) {
            std::cerr << "missing column " << name << "\\n";
            std::exit(1);
        }
        return static_cast<size_t>(it - head.begin());
    };
    const size_t d = at("date"), o = at("open"), h = at("high"), l = at("low"),
                 c = at("close"), v = at("volume");

    std::vector<std::string> dates;
    Bars bars;
    while (std::getline(file, line)) {
        if (trim(line).empty()) continue;
        std::vector<std::string> cols = split(line);
        dates.push_back(cols[d]);
        bars.open.push_back(std::stod(cols[o]));
        bars.high.push_back(std::stod(cols[h]));
        bars.low.push_back(std::stod(cols[l]));
        bars.close.push_back(std::stod(cols[c]));
        bars.volume.push_back(std::stod(cols[v]));
    }

    Signals result = signals(bars);
    for (size_t i = 0; i < dates.size(); ++i) {
        if (result.entry[i]) std::cout << "ENTRY " << dates[i] << "\\n";
        if (result.exit[i]) std::cout << "EXIT " << dates[i] << "\\n";
    }
    return 0;
}
'''

CPP_SYNTAX = {
    "price": lambda f: f"bars.{f}",
    "value": lambda v: f"constant(n, {v})",
    "series": lambda name: name,
    "macd": lambda name, out: f"{name}.{out}",
    "group": lambda fn, parts: f"{fn}({{{', '.join(parts)}}})",
    "never": "Flags(n, false)",
    "declare": lambda name, s: (
        f"const Macd {name} = macd(bars.close, {s[1]}, {s[2]}, {s[3]});" if s[0] == "macd" else
        f"const Series {name} = atr(bars.high, bars.low, bars.close, {s[1]});" if s[0] == "atr" else
        f"const Series {name} = {s[0]}(bars.close, {s[1]});"),
}


# ---------------------------------------------------------------- go
GO = '''@@HEADER@@
package main

import (
	"bufio"
	"fmt"
	"math"
	"os"
	"strconv"
	"strings"
)

// StopLossPct is the percent beyond your entry price. 0 means no stop-loss.
const StopLossPct = @@STOP@@

// Direction is "long" or "short".
const Direction = "@@DIRECTION@@"

type Bars struct {
	Open, High, Low, Close, Volume []float64
}

type Macd struct {
	Macd, Signal, Histogram []float64
}

func nans(n int) []float64 {
	out := make([]float64, n)
	for i := range out {
		out[i] = math.NaN()
	}
	return out
}

func sma(x []float64, period int) []float64 {
	out := nans(len(x))
	for i := period - 1; i < len(x); i++ {
		sum := 0.0
		for j := i - period + 1; j <= i; j++ {
			sum += x[j]
		}
		out[i] = sum / float64(period)
	}
	return out
}

// seeded is an exponential average that starts from the mean of the first
// period values.
func seeded(x []float64, period int, alpha float64) []float64 {
	out := nans(len(x))
	valid := []int{}
	for i, v := range x {
		if !math.IsNaN(v) {
			valid = append(valid, i)
		}
	}
	if len(valid) < period {
		return out
	}
	value := 0.0
	for k := 0; k < period; k++ {
		value += x[valid[k]]
	}
	value /= float64(period)
	out[valid[period-1]] = value
	for _, i := range valid[period:] {
		value = (1-alpha)*value + alpha*x[i]
		out[i] = value
	}
	return out
}

func ema(x []float64, period int) []float64 {
	return seeded(x, period, 2/(float64(period)+1))
}

func wilder(x []float64, period int) []float64 {
	return seeded(x, period, 1/float64(period))
}

func rsi(close []float64, period int) []float64 {
	gains, losses := nans(len(close)), nans(len(close))
	for i := 1; i < len(close); i++ {
		change := close[i] - close[i-1]
		if !math.IsNaN(change) {
			gains[i] = math.Max(change, 0)
			losses[i] = math.Max(-change, 0)
		}
	}
	gain, loss := wilder(gains, period), wilder(losses, period)
	out := make([]float64, len(close))
	for i := range out {
		total := gain[i] + loss[i]
		if total == 0 {
			out[i] = 50
		} else {
			out[i] = 100 * gain[i] / total
		}
	}
	return out
}

func macd(close []float64, fast, slow, signal int) Macd {
	f, s := ema(close, fast), ema(close, slow)
	line := make([]float64, len(close))
	for i := range line {
		line[i] = f[i] - s[i]
	}
	signalLine := ema(line, signal)
	histogram := make([]float64, len(close))
	for i := range histogram {
		histogram[i] = line[i] - signalLine[i]
	}
	return Macd{line, signalLine, histogram}
}

func atr(high, low, close []float64, period int) []float64 {
	trueRange := nans(len(close)) // the first bar has no previous close
	for i := 1; i < len(close); i++ {
		trueRange[i] = math.Max(high[i]-low[i],
			math.Max(math.Abs(high[i]-close[i-1]), math.Abs(low[i]-close[i-1])))
	}
	return wilder(trueRange, period)
}

func constant(n int, value float64) []float64 {
	out := make([]float64, n)
	for i := range out {
		out[i] = value
	}
	return out
}

// A comparison with a missing value (warm-up bars) is always false.
func compare(a, b []float64, test func(x, y float64) bool) []bool {
	out := make([]bool, len(a))
	for i := range a {
		out[i] = test(a[i], b[i])
	}
	return out
}

func gt(a, b []float64) []bool { return compare(a, b, func(x, y float64) bool { return x > y }) }
func lt(a, b []float64) []bool { return compare(a, b, func(x, y float64) bool { return x < y }) }
func ge(a, b []float64) []bool { return compare(a, b, func(x, y float64) bool { return x >= y }) }
func le(a, b []float64) []bool { return compare(a, b, func(x, y float64) bool { return x <= y }) }

func cross_above(a, b []float64) []bool {
	out := make([]bool, len(a))
	for i := 1; i < len(a); i++ {
		out[i] = a[i] > b[i] && a[i-1] <= b[i-1]
	}
	return out
}

func cross_below(a, b []float64) []bool {
	out := make([]bool, len(a))
	for i := 1; i < len(a); i++ {
		out[i] = a[i] < b[i] && a[i-1] >= b[i-1]
	}
	return out
}

func land(conditions ...[]bool) []bool {
	out := make([]bool, len(conditions[0]))
	for i := range out {
		out[i] = true
		for _, c := range conditions {
			out[i] = out[i] && c[i]
		}
	}
	return out
}

func lor(conditions ...[]bool) []bool {
	out := make([]bool, len(conditions[0]))
	for i := range out {
		for _, c := range conditions {
			out[i] = out[i] || c[i]
		}
	}
	return out
}

// Signals returns the entry and exit signals, one value per bar.
func Signals(bars Bars) (entry, exit []bool) {
	n := len(bars.Close)
	_ = n
@@BODY@@
	return
}

func fail(message string) {
	fmt.Fprintln(os.Stderr, message)
	os.Exit(1)
}

func main() {
	if len(os.Args) != 2 {
		fail("Usage: go run @@FILE@@ prices.csv")
	}
	file, err := os.Open(os.Args[1])
	if err != nil {
		fail(err.Error())
	}
	defer file.Close()

	scanner := bufio.NewScanner(file)
	if !scanner.Scan() {
		fail("empty file")
	}
	head := map[string]int{}
	for i, name := range strings.Split(scanner.Text(), ",") {
		head[strings.ToLower(strings.TrimSpace(name))] = i
	}
	for _, name := range []string{"date", "open", "high", "low", "close", "volume"} {
		if _, ok := head[name]; !ok {
			fail("missing column " + name)
		}
	}
	number := func(cols []string, name string) float64 {
		value, err := strconv.ParseFloat(strings.TrimSpace(cols[head[name]]), 64)
		if err != nil {
			fail("bad number: " + err.Error())
		}
		return value
	}

	var dates []string
	var bars Bars
	for scanner.Scan() {
		line := strings.TrimSpace(scanner.Text())
		if line == "" {
			continue
		}
		cols := strings.Split(line, ",")
		dates = append(dates, strings.TrimSpace(cols[head["date"]]))
		bars.Open = append(bars.Open, number(cols, "open"))
		bars.High = append(bars.High, number(cols, "high"))
		bars.Low = append(bars.Low, number(cols, "low"))
		bars.Close = append(bars.Close, number(cols, "close"))
		bars.Volume = append(bars.Volume, number(cols, "volume"))
	}

	entry, exit := Signals(bars)
	for i, date := range dates {
		if entry[i] {
			fmt.Println("ENTRY", date)
		}
		if exit[i] {
			fmt.Println("EXIT", date)
		}
	}
}
'''

GO_SYNTAX = {
    "price": lambda f: f"bars.{f.title()}",
    "value": lambda v: f"constant(n, {v})",
    "series": lambda name: name,
    "macd": lambda name, out: f"{name}.{out.title()}",
    "group": lambda fn, parts: f"{fn}({', '.join(parts)})",
    "never": "make([]bool, n)",
    "declare": lambda name, s: (
        f"{name} := macd(bars.Close, {s[1]}, {s[2]}, {s[3]})" if s[0] == "macd" else
        f"{name} := atr(bars.High, bars.Low, bars.Close, {s[1]})" if s[0] == "atr" else
        f"{name} := {s[0]}(bars.Close, {s[1]})"),
}


# ---------------------------------------------------------------- java
JAVA = '''@@HEADER@@
import java.io.BufferedReader;
import java.io.FileReader;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;

public class @@CLASS@@ {
    /** Percent beyond your entry price. 0 means no stop-loss. */
    public static final double STOP_LOSS_PCT = @@STOP@@;

    /** "long" or "short". */
    public static final String DIRECTION = "@@DIRECTION@@";

    public static final class Bars {
        public final double[] open, high, low, close, volume;

        public Bars(double[] open, double[] high, double[] low, double[] close, double[] volume) {
            this.open = open;
            this.high = high;
            this.low = low;
            this.close = close;
            this.volume = volume;
        }
    }

    public static final class Macd {
        public final double[] macd, signal, histogram;

        Macd(double[] macd, double[] signal, double[] histogram) {
            this.macd = macd;
            this.signal = signal;
            this.histogram = histogram;
        }
    }

    public static final class Signals {
        public final boolean[] entry, exit;

        Signals(boolean[] entry, boolean[] exit) {
            this.entry = entry;
            this.exit = exit;
        }
    }

    private static double[] nans(int n) {
        double[] out = new double[n];
        Arrays.fill(out, Double.NaN);
        return out;
    }

    private static double[] sma(double[] x, int period) {
        double[] out = nans(x.length);
        for (int i = period - 1; i < x.length; i++) {
            double sum = 0;
            for (int j = i - period + 1; j <= i; j++) sum += x[j];
            out[i] = sum / period;
        }
        return out;
    }

    /** Exponential average that starts from the mean of the first `period` values. */
    private static double[] seeded(double[] x, int period, double alpha) {
        double[] out = nans(x.length);
        List<Integer> valid = new ArrayList<>();
        for (int i = 0; i < x.length; i++) if (!Double.isNaN(x[i])) valid.add(i);
        if (valid.size() < period) return out;
        double value = 0;
        for (int k = 0; k < period; k++) value += x[valid.get(k)];
        value /= period;
        out[valid.get(period - 1)] = value;
        for (int k = period; k < valid.size(); k++) {
            int i = valid.get(k);
            value = (1 - alpha) * value + alpha * x[i];
            out[i] = value;
        }
        return out;
    }

    private static double[] ema(double[] x, int period) {
        return seeded(x, period, 2.0 / (period + 1));
    }

    private static double[] wilder(double[] x, int period) {
        return seeded(x, period, 1.0 / period);
    }

    private static double[] rsi(double[] close, int period) {
        double[] gains = nans(close.length), losses = nans(close.length);
        for (int i = 1; i < close.length; i++) {
            double change = close[i] - close[i - 1];
            if (!Double.isNaN(change)) {
                gains[i] = Math.max(change, 0);
                losses[i] = Math.max(-change, 0);
            }
        }
        double[] gain = wilder(gains, period), loss = wilder(losses, period);
        double[] out = new double[close.length];
        for (int i = 0; i < out.length; i++) {
            double total = gain[i] + loss[i];
            out[i] = total == 0 ? 50 : 100 * gain[i] / total;
        }
        return out;
    }

    private static Macd macd(double[] close, int fast, int slow, int signal) {
        double[] f = ema(close, fast), s = ema(close, slow);
        double[] line = new double[close.length];
        for (int i = 0; i < line.length; i++) line[i] = f[i] - s[i];
        double[] signalLine = ema(line, signal);
        double[] histogram = new double[close.length];
        for (int i = 0; i < histogram.length; i++) histogram[i] = line[i] - signalLine[i];
        return new Macd(line, signalLine, histogram);
    }

    private static double[] atr(double[] high, double[] low, double[] close, int period) {
        double[] trueRange = nans(close.length); // the first bar has no previous close
        for (int i = 1; i < close.length; i++) {
            trueRange[i] = Math.max(high[i] - low[i],
                Math.max(Math.abs(high[i] - close[i - 1]), Math.abs(low[i] - close[i - 1])));
        }
        return wilder(trueRange, period);
    }

    private static double[] constant(int n, double value) {
        double[] out = new double[n];
        Arrays.fill(out, value);
        return out;
    }

    // A comparison with a missing value (warm-up bars) is always false.
    private static boolean[] gt(double[] a, double[] b) {
        boolean[] o = new boolean[a.length];
        for (int i = 0; i < a.length; i++) o[i] = a[i] > b[i];
        return o;
    }

    private static boolean[] lt(double[] a, double[] b) {
        boolean[] o = new boolean[a.length];
        for (int i = 0; i < a.length; i++) o[i] = a[i] < b[i];
        return o;
    }

    private static boolean[] ge(double[] a, double[] b) {
        boolean[] o = new boolean[a.length];
        for (int i = 0; i < a.length; i++) o[i] = a[i] >= b[i];
        return o;
    }

    private static boolean[] le(double[] a, double[] b) {
        boolean[] o = new boolean[a.length];
        for (int i = 0; i < a.length; i++) o[i] = a[i] <= b[i];
        return o;
    }

    private static boolean[] cross_above(double[] a, double[] b) {
        boolean[] o = new boolean[a.length];
        for (int i = 1; i < a.length; i++) o[i] = a[i] > b[i] && a[i - 1] <= b[i - 1];
        return o;
    }

    private static boolean[] cross_below(double[] a, double[] b) {
        boolean[] o = new boolean[a.length];
        for (int i = 1; i < a.length; i++) o[i] = a[i] < b[i] && a[i - 1] >= b[i - 1];
        return o;
    }

    private static boolean[] land(boolean[]... conditions) {
        boolean[] o = new boolean[conditions[0].length];
        Arrays.fill(o, true);
        for (boolean[] c : conditions) for (int i = 0; i < o.length; i++) o[i] = o[i] && c[i];
        return o;
    }

    private static boolean[] lor(boolean[]... conditions) {
        boolean[] o = new boolean[conditions[0].length];
        for (boolean[] c : conditions) for (int i = 0; i < o.length; i++) o[i] = o[i] || c[i];
        return o;
    }

    /** Returns the entry and exit signals, one value per bar. */
    public static Signals signals(Bars bars) {
        int n = bars.close.length;
@@BODY@@
        return new Signals(entry, exit);
    }

    private static int column(String[] head, String name) {
        for (int i = 0; i < head.length; i++) if (head[i].equals(name)) return i;
        throw new IllegalArgumentException("missing column " + name);
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            System.err.println("Usage: java @@CLASS@@ prices.csv");
            System.exit(1);
        }
        List<String> dates = new ArrayList<>();
        List<double[]> rows = new ArrayList<>();
        try (BufferedReader reader = new BufferedReader(new FileReader(args[0]))) {
            String[] head = reader.readLine().split(",");
            for (int i = 0; i < head.length; i++) head[i] = head[i].trim().toLowerCase(Locale.ROOT);
            int d = column(head, "date"), o = column(head, "open"), h = column(head, "high"),
                l = column(head, "low"), c = column(head, "close"), v = column(head, "volume");
            String line;
            while ((line = reader.readLine()) != null) {
                if (line.trim().isEmpty()) continue;
                String[] cols = line.split(",");
                dates.add(cols[d].trim());
                rows.add(new double[] {
                    Double.parseDouble(cols[o].trim()), Double.parseDouble(cols[h].trim()),
                    Double.parseDouble(cols[l].trim()), Double.parseDouble(cols[c].trim()),
                    Double.parseDouble(cols[v].trim())});
            }
        }
        int count = rows.size();
        double[][] series = new double[5][count];
        for (int i = 0; i < count; i++) for (int k = 0; k < 5; k++) series[k][i] = rows.get(i)[k];

        Signals result = signals(new Bars(series[0], series[1], series[2], series[3], series[4]));
        for (int i = 0; i < count; i++) {
            if (result.entry[i]) System.out.println("ENTRY " + dates.get(i));
            if (result.exit[i]) System.out.println("EXIT " + dates.get(i));
        }
    }
}
'''

JAVA_SYNTAX = {
    "price": lambda f: f"bars.{f}",
    "value": lambda v: f"constant(n, {v})",
    "series": lambda name: name,
    "macd": lambda name, out: f"{name}.{out}",
    "group": lambda fn, parts: f"{fn}({', '.join(parts)})",
    "never": "new boolean[n]",
    "declare": lambda name, s: (
        f"Macd {name} = macd(bars.close, {s[1]}, {s[2]}, {s[3]});" if s[0] == "macd" else
        f"double[] {name} = atr(bars.high, bars.low, bars.close, {s[1]});" if s[0] == "atr" else
        f"double[] {name} = {s[0]}(bars.close, {s[1]});"),
}