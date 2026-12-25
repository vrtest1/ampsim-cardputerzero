#pragma once
#include <juce_dsp/juce_dsp.h>
#include <cmath>

// 小さな DSP 部品。すべてモノラル・double 精度。
namespace dsp
{
constexpr double pi = 3.14159265358979323846;

inline double dbToGain (double db) { return std::pow (10.0, db / 20.0); }

/** 双二次フィルター（RBJ, 転置直接形 II） */
struct Biquad
{
    double b0 = 1, b1 = 0, b2 = 0, a1 = 0, a2 = 0, z1 = 0, z2 = 0;

    void reset() { z1 = z2 = 0; }

    double process (double x)
    {
        const double y = b0 * x + z1;
        z1 = b1 * x - a1 * y + z2;
        z2 = b2 * x - a2 * y;
        return y;
    }

    void set (double B0, double B1, double B2, double A0, double A1, double A2)
    {
        b0 = B0 / A0; b1 = B1 / A0; b2 = B2 / A0; a1 = A1 / A0; a2 = A2 / A0;
    }

    void highPass (double sr, double f, double q)
    {
        const double w = 2 * pi * f / sr, c = std::cos (w), al = std::sin (w) / (2 * q);
        set ((1 + c) / 2, -(1 + c), (1 + c) / 2, 1 + al, -2 * c, 1 - al);
    }

    void lowPass (double sr, double f, double q)
    {
        const double w = 2 * pi * f / sr, c = std::cos (w), al = std::sin (w) / (2 * q);
        set ((1 - c) / 2, 1 - c, (1 - c) / 2, 1 + al, -2 * c, 1 - al);
    }

    void peak (double sr, double f, double q, double db)
    {
        const double A = std::pow (10.0, db / 40), w = 2 * pi * f / sr, c = std::cos (w), al = std::sin (w) / (2 * q);
        set (1 + al * A, -2 * c, 1 - al * A, 1 + al / A, -2 * c, 1 - al / A);
    }

    void highShelf (double sr, double f, double db)
    {
        const double A = std::pow (10.0, db / 40), w = 2 * pi * f / sr, c = std::cos (w);
        const double k = 2 * std::sqrt (A) * std::sin (w) * std::sqrt (0.5);
        set (A * ((A + 1) + (A - 1) * c + k), -2 * A * ((A - 1) + (A + 1) * c), A * ((A + 1) + (A - 1) * c - k),
             (A + 1) - (A - 1) * c + k, 2 * ((A - 1) - (A + 1) * c), (A + 1) - (A - 1) * c - k);
    }
};

/** 段間のカップリングコンデンサ（1次 HPF）とミラー容量（1次 LPF） */
struct Coupling
{
    double hpK = 0, lpK = 1, hp = 0, lp = 0;

    void set (double sr, double hpHz, double lpHz)
    {
        hpK = 1 - std::exp (-2 * pi * hpHz / sr);
        lpK = 1 - std::exp (-2 * pi * lpHz / sr);
    }
    void reset() { hp = lp = 0; }

    double process (double x)
    {
        hp += hpK * (x - hp);
        lp += lpK * ((x - hp) - lp);
        return lp;
    }
};

/** log(cosh(u)), u >= 0. cubic Hermite table */
struct LogCoshTable { static constexpr int N = 1024; static constexpr double H = 1.0/64; double v[2*(N+2)];
  LogCoshTable(){ for(int i=0;i<N+2;++i){double u=i*H; v[2*i]=u+std::log1p(std::exp(-2*u))-0.69314718055994531; v[2*i+1]=std::tanh(u)*H;} } };
inline const LogCoshTable logCoshTable;
inline double fastLogCosh (double u){ if(u>=16.0) return u-0.69314718055994531; const double p=u*64; const int i=(int)p; const double t=p-i; const double*q=logCoshTable.v+2*i;
  const double d=q[2]-q[0]; const double c2=3*d-2*q[1]-q[3], c3=q[1]+q[3]-2*d; return q[0]+t*(q[1]+t*(c2+t*c3)); }

/** 同じ表の微分から tanh(x) を求める（誤差 1e-6 未満） */
inline double fastTanh (double x)
{
    const double u = std::abs (x);
    if (u >= 16.0) return std::copysign (1.0, x);
    const double p = u * 64; const int i = (int) p; const double t = p - i; const double* q = logCoshTable.v + 2 * i;
    const double d = q[2] - q[0], c2 = 3 * d - 2 * q[1] - q[3], c3 = q[1] + q[3] - 2 * d;
    return std::copysign (64 * (q[1] + t * (2 * c2 + 3 * t * c3)), x);
}

/** 非対称の真空管風クリップ。原点の傾きは 1、正側は pos、負側は -neg で飽和する。
    折り返しノイズを減らすため、1 次の ADAA（原始関数の差分）で計算する */
struct Clipper
{
    double pos = 1, neg = 1, x1 = 0, F1 = 0;

    void set (double p, double n) { pos = p; neg = n; }
    void reset() { x1 = F1 = 0; }

    double process (double x)
    {
        const double F = integral (x), d = x - x1;
        const double y = std::abs (d) > 1.0e-4 ? (F - F1) / d : shape (0.5 * (x + x1));
        x1 = x; F1 = F;
        return y;
    }

private:
    double shape (double x) const
    {
        const double k = x >= 0 ? pos : neg;
        return k * fastTanh (x / k);
    }
    double integral (double x) const
    {
        const double k = x >= 0 ? pos : neg, u = std::abs (x) / k;
        return k * k * fastLogCosh (u);
    }
};

/** Fender / Marshall 型のパッシブ・トーンスタック。
    D. T. Yeh の解析式による 3 次の伝達関数を双一次変換したもの */
struct ToneStack
{
    struct Parts { double R1, R2, R3, R4, C1, C2, C3; };

    static Parts fender()   { return { 250e3, 250e3, 10e3, 100e3, 120e-12, 100e-9, 47e-9 }; }
    static Parts marshall() { return { 220e3, 1e6, 25e3, 33e3, 470e-12, 22e-9, 22e-9 }; }

    struct Analog { double b1, b2, b3, a1, a2, a3; };

    /** t, m, l は 0..1 のポット位置（l は対数カーブ適用後） */
    static Analog analog (const Parts& p, double t, double m, double l)
    {
        const double R1 = p.R1, R2 = p.R2, R3 = p.R3, R4 = p.R4, C1 = p.C1, C2 = p.C2, C3 = p.C3;
        const double C123 = C1 * C2 * C3;
        Analog r;
        r.b1 = t * C1 * R1 + m * C3 * R3 + l * (C1 * R2 + C2 * R2) + (C1 * R3 + C2 * R3);
        r.b2 = t * (C1 * C2 * R1 * R4 + C1 * C3 * R1 * R4) - m * m * (C1 * C3 * R3 * R3 + C2 * C3 * R3 * R3)
             + m * (C1 * C3 * R1 * R3 + C1 * C3 * R3 * R3 + C2 * C3 * R3 * R3)
             + l * (C1 * C2 * R1 * R2 + C1 * C2 * R2 * R4 + C1 * C3 * R2 * R4)
             + l * m * (C1 * C3 * R2 * R3 + C2 * C3 * R2 * R3)
             + (C1 * C2 * R1 * R3 + C1 * C2 * R3 * R4 + C1 * C3 * R3 * R4);
        r.b3 = l * m * (C123 * R1 * R2 * R3 + C123 * R2 * R3 * R4)
             - m * m * (C123 * R1 * R3 * R3 + C123 * R3 * R3 * R4)
             + m * (C123 * R1 * R3 * R3 + C123 * R3 * R3 * R4)
             + t * C123 * R1 * R3 * R4 - t * m * C123 * R1 * R3 * R4 + t * l * C123 * R1 * R2 * R4;
        r.a1 = (C1 * R1 + C1 * R3 + C2 * R3 + C2 * R4 + C3 * R4) + m * C3 * R3 + l * (C1 * R2 + C2 * R2);
        r.a2 = m * (C1 * C3 * R1 * R3 - C2 * C3 * R3 * R4 + C1 * C3 * R3 * R3 + C2 * C3 * R3 * R3)
             + l * m * (C1 * C3 * R2 * R3 + C2 * C3 * R2 * R3)
             - m * m * (C1 * C3 * R3 * R3 + C2 * C3 * R3 * R3)
             + l * (C1 * C2 * R2 * R4 + C1 * C2 * R1 * R2 + C1 * C3 * R2 * R4 + C2 * C3 * R2 * R4)
             + (C1 * C2 * R1 * R4 + C1 * C3 * R1 * R4 + C1 * C2 * R3 * R4 + C1 * C2 * R1 * R3 + C1 * C3 * R3 * R4 + C2 * C3 * R3 * R4);
        r.a3 = l * m * (C123 * R1 * R2 * R3 + C123 * R2 * R3 * R4)
             - m * m * (C123 * R1 * R3 * R3 + C123 * R3 * R3 * R4)
             + m * (C123 * R3 * R3 * R4 + C123 * R1 * R3 * R3 - C123 * R1 * R3 * R4)
             + l * C123 * R1 * R2 * R4 + C123 * R1 * R3 * R4;
        return r;
    }

    double b[4] { 1, 0, 0, 0 }, a[4] { 1, 0, 0, 0 }, z[3] {};

    void reset() { z[0] = z[1] = z[2] = 0; }

    void set (const Parts& p, double sr, double t, double m, double l)
    {
        const auto r = analog (p, t, m, l);
        const double c = 2 * sr, c2 = c * c, c3 = c2 * c;
        const double B1 = r.b1 * c, B2 = r.b2 * c2, B3 = r.b3 * c3;
        const double A1 = r.a1 * c, A2 = r.a2 * c2, A3 = r.a3 * c3;
        const double a0 = 1 + A1 + A2 + A3;
        b[0] = (B1 + B2 + B3) / a0;
        b[1] = (B1 - B2 - 3 * B3) / a0;
        b[2] = (-B1 - B2 + 3 * B3) / a0;
        b[3] = (-B1 + B2 - B3) / a0;
        a[1] = (3 + A1 - A2 - 3 * A3) / a0;
        a[2] = (3 - A1 - A2 + 3 * A3) / a0;
        a[3] = (1 - A1 + A2 - A3) / a0;
    }

    double process (double x)
    {
        const double y = b[0] * x + z[0];
        z[0] = b[1] * x - a[1] * y + z[1];
        z[1] = b[2] * x - a[2] * y + z[2];
        z[2] = b[3] * x - a[3] * y;
        return y;
    }
};

/** ノイズゲート。検出は歪む前の入力で行い、減衰は歪んだ後にかける。
    （歪みの前で下げると、大きなゲインに打ち消されて切れが悪くなるため） */
struct NoiseGate
{
    Biquad keyHp;
    double sr = 48000, env = 0, gain = 0, envRel = 0, attack = 0, release = 0;
    double openAt = 0, closeAt = 0;
    int hold = 0, holdSamples = 0;
    bool open = false;

    void prepare (double sampleRate)
    {
        sr = sampleRate;
        keyHp.highPass (sr, 70, 0.707);
        envRel = std::exp (-1 / (0.012 * sr));
        attack = 1 - std::exp (-1 / (0.0005 * sr));
        holdSamples = (int) (0.025 * sr);
        reset();
    }
    void reset() { keyHp.reset(); env = 0; gain = 0; hold = 0; open = false; }

    /** knob: 0..10。0 でオフ */
    void set (double knob, double releaseSeconds)
    {
        openAt  = knob < 0.05 ? 0.0 : dbToGain (-78 + 4.4 * knob);
        closeAt = openAt * 0.5;
        release = 1 - std::exp (-1 / (releaseSeconds * sr));
    }

    double process (double key)
    {
        env = std::max (std::abs (keyHp.process (key)), env * envRel);
        if (env >= openAt)       { open = true; hold = holdSamples; }
        else if (env > closeAt)  { if (open) hold = holdSamples; }
        else if (hold > 0)       --hold;
        else                     open = false;
        gain += ((open ? 1.0 : 0.0) - gain) * (open ? attack : release);
        return gain;
    }
};

/** テープエコー風のディレイ。繰り返すたびに高域と低域が痩せていく */
struct TapeEcho
{
    static constexpr double maxSeconds = 0.8;
    std::vector<double> line;
    size_t pos = 0;
    double delay = 1, target = 1, feedback = 0.28;
    Biquad hp, lp;

    void prepare (double sr, double seconds)
    {
        line.assign ((size_t) std::lround (sr * maxSeconds) + 4, 0.0);
        hp.highPass (sr, 160, 0.707); lp.lowPass (sr, 3000, 0.707);
        hp.reset(); lp.reset(); pos = 0;
        delay = target = (double) std::lround (sr * seconds);
    }

    /** 間隔（サンプル数）と繰り返し。jump なら即座に、そうでなければテープの速さを変えたように滑らかに動かす */
    void set (double samples, double fb, bool jump)
    {
        target = std::clamp (std::round (samples), 1.0, (double) line.size() - 3);
        feedback = fb;
        if (jump) delay = target;
    }

    /** 遅れて聞こえる成分だけを返す */
    double process (double x)
    {
        delay += std::clamp (target - delay, -0.4, 0.4);
        const size_t whole = (size_t) delay, n = line.size();
        const double frac = delay - (double) whole;
        size_t i = pos + n - whole; if (i >= n) i -= n;
        double y = line[i];
        if (frac > 0) y += frac * (line[i == 0 ? n - 1 : i - 1] - y);
        line[pos] = lp.process (hp.process (x + feedback * y));
        if (++pos >= n) pos = 0;
        return y;
    }
};

/** スプリング風リバーブ。オールパスの連なりで低域ほど早く届く「ピチャッ」という分散を作る */
class SpringReverb
{
public:
    void prepare (double sampleRate)
    {
        sr = sampleRate;
        const double times[2] = { 0.0371, 0.0459 };
        for (int s = 0; s < 2; ++s)
        {
            auto& sp = springs[s];
            sp.k = juce::jmax (1, (int) std::lround (sr / 11000.0));
            sp.ap.assign ((size_t) (stages * sp.k), 0.0);
            sp.line.assign ((size_t) std::lround (times[s] * sr), 0.0);
            sp.feedback = std::pow (10.0, -3 * (times[s] + 0.004) / 2.2);
        }
        inHp.highPass (sr, 180, 0.707);
        inLp.lowPass (sr, 4500, 0.707);
        damp = 1 - std::exp (-2 * pi * 3800 / sr);
        reset();
    }

    void reset()
    {
        for (auto& s : springs)
        {
            std::fill (s.ap.begin(), s.ap.end(), 0.0);
            std::fill (s.line.begin(), s.line.end(), 0.0);
            s.pos = s.apPos = 0;
            s.lp = 0;
        }
        inHp.reset(); inLp.reset();
    }

    void process (double x, double& l, double& r)
    {
        const double in = inLp.process (inHp.process (x));
        const double a = run (springs[0], in), b = run (springs[1], in);
        l = a + 0.45 * b;
        r = b + 0.45 * a;
    }

private:
    static constexpr int stages = 48;
    struct Spring
    {
        std::vector<double> ap, line;
        int k = 4, apPos = 0, pos = 0;
        double lp = 0, feedback = 0;
    };

    double run (Spring& s, double in)
    {
        constexpr double c = 0.55;
        const double out = s.line[(size_t) s.pos];
        s.lp += damp * (out - s.lp);
        double v = in - s.feedback * s.lp;
        double* st = s.ap.data() + s.apPos * stages;   // k サンプル前の状態
        for (int i = 0; i < stages; ++i)
        {
            const double y = c * v + st[i];
            st[i] = v - c * y;
            v = y;
        }
        if (++s.apPos >= s.k) s.apPos = 0;
        s.line[(size_t) s.pos] = v;
        if (++s.pos >= (int) s.line.size()) s.pos = 0;
        return out;
    }

    double sr = 48000, damp = 1;
    Spring springs[2];
    Biquad inHp, inLp;
};
} // namespace dsp
