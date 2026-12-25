#pragma once
#include <algorithm>
#include <cmath>
#include <vector>

/** チューナーの音程検出。48kHz の生の入力（最新 N サンプル）から基本周波数を求める。
    1/4 に間引いて YIN で周期を見つけ、何周期も先の一致点を使って細かく追い込む */
class Tuner
{
public:
    static constexpr int N = 10240, D = 4, M = N / D;      // 213ms → 12kHz で 2560 点
    static constexpr double rate = 48000.0 / D;

    /** 見つからなければ 0。x は古い順に N サンプル */
    double detect (const float* x)
    {
        // 低域だけを残して間引く（ハン窓 33 点の FIR、約 3kHz まで）。弦の倍音のうち低いものだけで十分
        if (fir.empty())
        {
            double sum = 0;
            for (int i = 0; i < L; ++i) { const double t = (i - L / 2) * 2 * 2200.0 / 48000.0, w = 0.5 - 0.5 * std::cos (2 * pi * (i + 1) / (L + 1));
                fir.push_back ((float) ((std::abs (t) < 1e-9 ? 1.0 : std::sin (pi * t) / (pi * t)) * w)); sum += fir.back(); }
            for (auto& f : fir) f = (float) (f / sum);
        }
        const int n = (N - L) / D;
        y.resize ((size_t) n);
        double mean = 0, energy = 0;
        for (int i = 0; i < n; ++i) { float s = 0; for (int k = 0; k < L; ++k) s += fir[(size_t) k] * x[i * D + k]; y[(size_t) i] = s; mean += s; }
        mean /= n;
        for (auto& v : y) { v -= (float) mean; energy += v * v; }
        if (energy / n < 1.0e-8) return 0;                 // 約 -80dBFS より小さい
        // YIN（累積平均で正規化した差）
        const int maxLag = (int) (rate / 38), W = n - 2 * maxLag;
        d.assign ((size_t) maxLag + 2, 1.0);
        double cum = 0;
        for (int lag = 1; lag <= maxLag + 1; ++lag) { cum += diff (lag, W + maxLag - 1); d[(size_t) lag] = cum > 0 ? diffLast * lag / cum : 1; }
        const int lo = (int) (rate / 1400); int best = 0;
        for (int lag = lo; lag <= maxLag; ++lag)
            if (d[(size_t) lag] < 0.15) { while (lag < maxLag && d[(size_t) lag + 1] < d[(size_t) lag]) ++lag; best = lag; break; }
        if (best == 0) return 0;
        double period = best + vertex (d[(size_t) best - 1], d[(size_t) best], d[(size_t) best + 1]);
        // k 周期先の谷を順に倍へ伸ばして追い込む。窓を保てる範囲（n の 6 割）まで
        for (int k = 2; period * k < n * 0.6; k *= 2)
        {
            const int c = (int) std::lround (period * k), w = n - c - 3; int at = c; double v = 1e30;
            for (int j = c - 2; j <= c + 2; ++j) { const double e = diff (j, w); if (e < v) { v = e; at = j; } }
            const double p = (at + vertex (diff (at - 1, w), v, diff (at + 1, w))) / k;
            if (std::abs (p / period - 1) > 0.02) break;
            period = p;
        }
        return rate / period;
    }

private:
    static constexpr int L = 33;
    static constexpr double pi = 3.14159265358979323846;
    std::vector<float> fir, y;
    std::vector<double> d;
    double diffLast = 0;

    double diff (int lag, int w)
    {
        float s = 0;
        for (int i = 0; i < w; ++i) { const float e = y[(size_t) i] - y[(size_t) (i + lag)]; s += e * e; }
        return diffLast = s;
    }
    static double vertex (double a, double b, double c)
    {
        const double q = a - 2 * b + c;
        return q > 1e-12 ? std::clamp (0.5 * (a - c) / q, -1.0, 1.0) : 0.0;
    }
};
