#pragma once
#include <juce_dsp/juce_dsp.h>
#include <complex>
#include <vector>

/** 同梱の簡易キャビネット IR。実測ではなく、目標の周波数特性を最小位相の IR に変換して合成する */
namespace cab
{
struct Point { double hz, db; };

inline std::vector<Point> curve (bool thrash)
{
    // オンマイク（ダイナミックマイク）で録った密閉 4x12 / 後面開放 2x12 のおおまかな傾向
    if (thrash)
        return { {20,-40},{45,-18},{70,-3},{95,2},{125,3.5},{180,2},{280,0},{420,-0.5},{650,0},{1000,1},
                 {1500,2.5},{2100,4.5},{2800,6},{3600,5},{4400,1.5},{5000,-3},{6000,-13},{7500,-24},{10000,-38},{20000,-65} };

    return { {20,-34},{45,-16},{75,-4},{105,2},{150,2},{250,0},{400,-2},{650,-3},{1000,-1.5},
             {1600,1},{2400,4},{3200,5},{4200,3},{5200,-1},{6500,-9},{8500,-19},{12000,-32},{20000,-52} };
}

inline double targetDb (const std::vector<Point>& c, double hz, bool thrash)
{
    double db = c.back().db;
    if (hz <= c.front().hz)
        db = c.front().db;
    else
        for (size_t i = 1; i < c.size(); ++i)
            if (hz < c[i].hz)
            {
                const double t = std::log (hz / c[i - 1].hz) / std::log (c[i].hz / c[i - 1].hz);
                const double s = 0.5 * t + 0.5 * t * t * (3 - 2 * t);
                db = c[i - 1].db + (c[i].db - c[i - 1].db) * s;
                break;
            }

    // コーン分割振動を模した細かい山谷。平らすぎると作り物っぽく聞こえる
    const double o = std::log2 (juce::jmax (hz, 1.0) / 400.0);
    if (o > 0)
    {
        const double p = thrash ? 0.0 : 1.7, depth = juce::jmin (1.0, o);
        db += depth * (1.1 * std::sin (9.1 * o + p) + 0.9 * std::sin (17.3 * o + 2 * p) + 0.7 * std::sin (31.7 * o + 3 * p));
    }
    return db;
}

inline juce::AudioBuffer<float> make (bool thrash, double sr)
{
    using C = std::complex<float>;
    const int order = sr > 100000 ? 15 : (sr > 50000 ? 14 : 13);
    const int n = 1 << order;
    juce::dsp::FFT fft (order);
    std::vector<C> a ((size_t) n), b ((size_t) n);
    const auto c = curve (thrash);

    // 対数振幅 → ケプストラム → 因果化 → 最小位相スペクトル → IR
    for (int i = 0; i < n; ++i)
    {
        const double hz = juce::jmin (i, n - i) * sr / n;
        a[(size_t) i] = (float) (targetDb (c, hz, thrash) * std::log (10.0) / 20.0);
    }
    fft.perform (a.data(), b.data(), true);
    for (int i = 1; i < n / 2; ++i) b[(size_t) i] *= 2.0f;
    for (int i = n / 2 + 1; i < n; ++i) b[(size_t) i] = 0;
    fft.perform (b.data(), a.data(), false);
    for (auto& v : a) v = std::exp (v);
    fft.perform (a.data(), b.data(), true);

    const int len = juce::jmin (n / 2, (int) (0.042 * sr)), fade = len / 3;
    juce::AudioBuffer<float> ir (1, len);
    for (int i = 0; i < len; ++i)
    {
        const int left = len - i;
        const float w = left < fade ? 0.5f - 0.5f * std::cos (juce::MathConstants<float>::pi * (float) left / (float) fade) : 1.0f;
        ir.setSample (0, i, b[(size_t) i].real() * w);
    }
    return ir;
}
} // namespace cab
