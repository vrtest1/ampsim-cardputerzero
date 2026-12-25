#pragma once
#include "DspBlocks.h"
#include "CabinetIR.h"
#include <atomic>

enum ParamId { pGain, pBass, pMid, pTreble, pPresence, pMaster, pGate, pReverb, numParams };
enum AmpId { ampClean, ampThrash, numAmps };

inline const char* const paramNames[numParams] = { "Gain", "Bass", "Mid", "Treble", "Presence", "Master", "Gate", "Reverb" };
inline const char* const ampNames[numAmps] = { "Clean", "Thrash" };
inline constexpr float paramDefaults[numAmps][numParams] = {
    { 4.0f, 5.0f, 5.5f, 6.0f, 5.0f, 5.0f, 1.5f, 3.0f },
    { 6.5f, 5.0f, 6.0f, 6.5f, 5.5f, 5.0f, 5.0f, 0.0f } };

/** 回路の種類。Crunch（ブーストのない古い Marshall 系）、Fuzz（その手前にファズを足したもの）、
    Brown（手前に滑らかな増幅段を足し、薄いテープエコーを掛けたもの）は、
    Thrash のノブとキャビネットを共有する */
enum VoiceId { voiceClean, voiceThrash, voiceCrunch, voiceFuzz, voiceBrown, numVoices };

/** プリセットボタン。Thrash のノブに適用する値（並びは ParamId と同じ）と、使う回路 */
struct Preset { const char* name; VoiceId voice; float knobs[numParams]; };
inline constexpr int numPresets = 4;
inline constexpr Preset presets[numPresets] = {
    { "KK",    voiceThrash, { 8.5f, 5.0f, 8.0f, 6.5f, 7.0f, 5.0f, 6.5f, 0.0f } },
    { "Angus", voiceCrunch, { 6.0f, 4.0f, 7.0f, 6.5f, 1.0f, 7.5f, 1.5f, 0.0f } },
    { "JIMI",  voiceFuzz,   { 5.0f, 5.0f, 7.0f, 7.0f, 6.0f, 6.5f, 2.0f, 0.0f } },
    { "Van",   voiceBrown,  { 7.0f, 5.0f, 6.0f, 6.0f, 6.0f, 6.5f, 3.0f, 1.5f } } };

/** 1 台のアンプ（プリアンプ〜パワーアンプ）。オーバーサンプリングされた信号を処理する。
    音作りの定数はこのクラスに集めてある */
class AmpVoice
{
public:
    void prepare (VoiceId t, double oversampledRate)
    {
        type = t; sr = oversampledRate;
        const bool th = type != voiceClean, crunch = type >= voiceCrunch, brown = type == voiceBrown;
        parts = th ? dsp::ToneStack::marshall() : dsp::ToneStack::fender();

        inputHp.highPass (sr, brown ? 90 : crunch ? 55 : th ? 105 : 30, 0.707);          // Thrash: 歪みの前で低域を削る
        inputPeak.peak (sr, brown ? 900 : crunch ? 1600 : th ? 750 : 2500, 0.55, brown ? 4.5 : crunch ? 2.5 : th ? 6 : 1.5); // Thrash: ブースト相当の中域
        if (crunch)
        {
            c1.set (sr, 40, 14000);
            c2.set (sr, 45, 11000);
            c3.set (sr, 20, 12000);
            v1.set (1.6, 1.2); v2.set (1.1, 0.8); v4.set (1.1, 1.4);
            c0.set (sr, 45, 6500); v0.set (1.0, 0.6); v3.set (1.0, 0.4);   // ファズ（Fuzz のときだけ使う）
            if (brown) { c0.set (sr, 90, 8000); v0.set (1.2, 1.0); c3.set (sr, 25, 8000); }
        }
        else if (th)
        {
            c1.set (sr, 90, 10000);
            c2.set (sr, 150, 8000);
            c3.set (sr, 30, 7000);
            v0.set (1.2, 1.2); v1.set (1.6, 1.1); v2.set (0.9, 1.3); v3.set (1.2, 0.45); v4.set (1.0, 1.4);
        }
        else
        {
            c1.set (sr, 12, 18000);
            c2.set (sr, 20, 16000);
            c3.set (sr, 15, 14000);
            v1.set (1.6, 1.2); v2.set (1.3, 0.95);
        }
        resonance.peak (sr, th ? 110 : 95, 1.1, crunch ? 2.5 : th ? 4.0 : 2.0);  // スピーカーの共振による低域の盛り上がり
        outDc.highPass (sr, 25, 0.707);
        sagAtt = 1 - std::exp (-1 / (0.008 * sr));
        sagRel = 1 - std::exp (-1 / (0.14 * sr));
        reset();
    }

    void reset()
    {
        for (auto* b : { &inputHp, &inputPeak, &resonance, &presence, &outDc }) b->reset();
        for (auto* c : { &c0, &c1, &c2, &c3 }) c->reset();
        for (auto* v : { &v0, &v1, &v2, &v3, &v4 }) v->reset();
        tone.reset();
        sag = 0;
        first = true;
    }

    /** ノブの値（0..10）を反映する。短いブロックごとに呼ぶ */
    void setKnobs (const float* k)
    {
        const bool th = type != voiceClean, crunch = type >= voiceCrunch;
        const double g = k[pGain] / 10.0, m = k[pMaster] / 10.0;
        gainTarget   = g < 0.001 ? 0 : (crunch ? dsp::dbToGain (-30 + 30 * g) : th ? dsp::dbToGain (-38 + 38 * std::pow (g, 0.8)) : dsp::dbToGain (-26 + 32 * g));
        masterTarget = m < 0.001 ? 0 : dsp::dbToGain (-38 + 50 * std::pow (m, 0.75));
        if (first) { gain = gainTarget; master = masterTarget; }

        const float eq[4] = { k[pBass], k[pMid], k[pTreble], k[pPresence] };
        if (first || std::memcmp (eq, lastEq, sizeof eq) != 0)
        {
            std::memcpy (lastEq, eq, sizeof eq);
            const double l = std::exp ((eq[0] / 10.0 - 1) * 3.4);
            tone.set (parts, sr, eq[2] / 10.0, eq[1] / 10.0, l);
            presence.highShelf (sr, th ? 2800 : 3500, eq[3] * (th ? 0.7 : 0.8) - (th ? 3 : 2));
        }
        first = false;
    }

    void process (float* x, int n)
    {
        const double dg = (gainTarget - gain) / n, dm = (masterTarget - master) / n;
        for (int i = 0; i < n; ++i)
        {
            gain += dg; master += dm;
            const double s = inputPeak.process (inputHp.process (x[i]));
            x[i] = (float) power (type == voiceThrash ? thrashPre (s) : type == voiceCrunch ? crunchPre (s * 4.0) : type == voiceFuzz ? crunchPre (fuzz (s)) : type == voiceBrown ? crunchPre (c0.process (v0.process (s * 9.0)) * 1.3) : cleanPre (s));
        }
    }

private:
    double cleanPre (double s)
    {
        s = c1.process (v1.process (s * 2.5));
        s = tone.process (s) * 9.0;                       // トーンスタックの損失を補う回復段
        s = c2.process (v2.process (s * 5.0 * gain));
        return c3.process (s) * 0.8 * master;
    }

    double thrashPre (double s)
    {
        s = v0.process (s * 2.2);              // ブースト
        s = c1.process (v1.process (s * 7.0));
        s = c2.process (v2.process (s * 14.0 * gain));
        s = c3.process (v3.process (s * 7.0)); // バイアスの深い段。強い非対称クリップ
        s = v4.process (s * 1.6);              // カソードフォロワ
        return tone.process (s) * 2.2 * master;
    }

    /** ゲルマニウム・ファズ風の 2 段クリップ。上下非対称に潰れ、高域は少し丸くなる */
    double fuzz (double s)
    {
        return c0.process (v3.process (v0.process (s * 10.0) * 6.0)) * 0.3;
    }

    /** Angus では入力を +12dB して渡す（KK と同じ入力ゲインのまま歪むようにするため） */
    double crunchPre (double s)
    {
        s = c1.process (v1.process (s * 4.0));
        s = c2.process (v2.process (s * 9.0 * gain));
        s = c3.process (v4.process (s * 1.5));
        return tone.process (s) * 2.6 * master;           // 残りの歪みはパワーアンプで作る
    }

    double power (double s)
    {
        const bool th = type == voiceThrash;
        s = resonance.process (s);
        const double headroom = (th ? 0.9 : 1.1) / (1 + (th ? 0.15 : 0.35) * sag);
        const double y = headroom * dsp::fastTanh (s / headroom);
        const double level = std::abs (y);
        sag += (level - sag) * (level > sag ? sagAtt : sagRel);
        return outDc.process (presence.process (y));
    }

    VoiceId type = voiceClean;
    double sr = 192000;
    dsp::ToneStack::Parts parts {};
    dsp::ToneStack tone;
    dsp::Biquad inputHp, inputPeak, resonance, presence, outDc;
    dsp::Coupling c0, c1, c2, c3;
    dsp::Clipper v0, v1, v2, v3, v4;
    double gain = 0, gainTarget = 0, master = 0, masterTarget = 0;
    double sag = 0, sagAtt = 0, sagRel = 0;
    float lastEq[4] {};
    bool first = true;
};

/** 全体の信号の流れ。画面とは atomic の値だけでやり取りする */
class AmpEngine
{
public:
    AmpEngine()
    {
        for (int a = 0; a < numAmps; ++a)
            for (int p = 0; p < numParams; ++p)
                params[a][p] = paramDefaults[a][p];
    }

    std::atomic<float> params[numAmps][numParams];
    std::atomic<int>   amp { ampClean };
    std::atomic<int>   thrashVoice { voiceThrash };   // Thrash をどの回路で鳴らすか（プリセット用）
    std::atomic<int>   cabinet { ampClean };          // 0 = 2x12、1 = 4x12
    std::atomic<float> boost { 0.0f };                // 0..10。歪みの手前で band の音域を最大 18dB 持ち上げる
    std::atomic<int>   boostBand { 1 };               // 0 = 低め（250Hz）、1 = 中域（800Hz）、2 = 高域（1.8kHz より上。トレブルブースター風）
    std::atomic<float> echoLevel { 0.0f }, echoMs { 300.0f }, echoRepeat { 4.0f };   // Van の元の値は 4 / 300 / 4
    std::atomic<float> inputDb { 0.0f }, outputDb { -12.0f };
    std::atomic<float> inPeak { 0.0f }, outPeak { 0.0f };   // メーター用。画面側が読んで 0 に戻す

    int osFactor = 3;

    /** オーディオ停止中に呼ぶこと */
    void prepare (double sampleRate, int maxBlock)
    {
        sr = sampleRate; maxBlockSize = maxBlock;
        const int factor = osFactor;   // CardputerZero 版: 2 = 4 倍、3 = 8 倍   // 48k なら 8 倍
        os = std::make_unique<juce::dsp::Oversampling<float>> (1, factor,
                juce::dsp::Oversampling<float>::filterHalfBandPolyphaseIIR, false);
        os->initProcessing (chunk);
        for (int a = 0; a < numAmps; ++a)
        {
            convs[a] = std::make_unique<juce::dsp::Convolution>();
            {
                const juce::ScopedLock sl (irLock);
                auto ir = userIr[a].getNumSamples() > 0 ? userIr[a] : cab::make (a == ampThrash, sr);
                const double rate = userIr[a].getNumSamples() > 0 ? userIrRate[a] : sr;
                const juce::SpinLock::ScopedLockType pl (pendingLock);
                pending[a].ready = false;
                convs[a]->loadImpulseResponse (std::move (ir), rate, juce::dsp::Convolution::Stereo::no,
                                               juce::dsp::Convolution::Trim::no, juce::dsp::Convolution::Normalise::yes);
            }
            convs[a]->prepare ({ sr, (juce::uint32) maxBlock, 1 });
        }
        for (int v = 0; v < numVoices; ++v) voices[v].prepare ((VoiceId) v, sr * (1 << factor));
        gate.prepare (sr);
        reverb.prepare (sr);
        echo.prepare (sr, 0.3);
        echoMix = 0;
        mono.assign ((size_t) maxBlock, 0.0f);
        gateGain.assign ((size_t) maxBlock, 0.0f);
        smoothK = 1 - std::exp (-chunk / (0.015 * sr));
        current = amp.load();
        voice = wantedVoice();
        cab = cabinet.load();
        boostFilter.reset(); boostDb = 0; band = -1;
        for (int p = 0; p < numParams; ++p) knobs[p] = params[current][p].load();
        inGain = dsp::dbToGain (inputDb.load());
        outGain = dsp::dbToGain (outputDb.load());
        fade = 0;
    }

    int getLatencySamples() const { return os ? (int) std::lround (os->getLatencyInSamples()) : 0; }

    /** 画面スレッドから呼ぶ。空のバッファを渡すと内蔵の IR に戻る */
    void setUserIR (int a, juce::AudioBuffer<float> ir, double rate)
    {
        const juce::ScopedLock sl (irLock);
        userIr[a] = ir;
        userIrRate[a] = rate;
        const bool builtIn = ir.getNumSamples() == 0;
        auto next = builtIn ? cab::make (a == ampThrash, sr) : std::move (ir);
        const juce::SpinLock::ScopedLockType pl (pendingLock);
        pending[a].buffer = std::move (next);
        pending[a].rate = builtIn ? sr : rate;
        pending[a].ready = true;
    }

    void process (const float* in, float* outL, float* outR, int n)
    {
        juce::ScopedNoDenormals noDenormals;
        for (int pos = 0; pos < n; pos += maxBlockSize)
        {
            const int len = juce::jmin (maxBlockSize, n - pos);
            processBlock (in != nullptr ? in + pos : nullptr, outL + pos, outR + pos, len);
        }
    }

private:
    static constexpr int chunk = 32;

    void processBlock (const float* in, float* outL, float* outR, int n)
    {
        takePendingIRs();

        // アンプの切り替えは、音を絞り切ってから行う
        const int wanted = wantedVoice();
        const int wantedCab = cabinet.load (std::memory_order_relaxed);
        const bool same = wanted == voice && wantedCab == cab;
        if (! same && fade <= 0)
        {
            cab = wantedCab;
            voice = wanted;
            current = voice == voiceClean ? ampClean : ampThrash;
            voices[voice].reset();
            convs[cab]->reset();
            boostFilter.reset();
            for (int p = 0; p < numParams; ++p) knobs[p] = params[current][p].load (std::memory_order_relaxed);
        }
        const double fadeStep = (same ? 1.0 : -1.0) / (0.006 * sr);

        // 入力とゲートの検出
        const double inTarget = dsp::dbToGain (inputDb.load (std::memory_order_relaxed));
        gate.set (params[current][pGate].load (std::memory_order_relaxed), voice == voiceThrash ? 0.035 : 0.12);
        float peak = 0;
        for (int i = 0; i < n; ++i)
        {
            inGain += (inTarget - inGain) * 0.002;
            const float x = in != nullptr && std::isfinite (in[i]) ? (float) (in[i] * inGain) : 0.0f;
            mono[(size_t) i] = x;
            peak = juce::jmax (peak, std::abs (x));
            gateGain[(size_t) i] = (float) gate.process (x);
        }
        raise (inPeak, peak);

        // プリアンプ〜パワーアンプ
        for (int pos = 0; pos < n; pos += chunk)
        {
            const int len = juce::jmin (chunk, n - pos);
            applyBoost (mono.data() + pos, len);
            for (int p = 0; p < numParams; ++p)
            {
                const float t = params[current][p].load (std::memory_order_relaxed);
                knobs[p] += (t - knobs[p]) * (float) smoothK;
                if (std::abs (t - knobs[p]) < 0.002f) knobs[p] = t;
            }
            voices[voice].setKnobs (knobs);

            float* ch[] = { mono.data() + pos };
            juce::dsp::AudioBlock<float> block (ch, 1, (size_t) len);
            auto up = os->processSamplesUp (block);
            voices[voice].process (up.getChannelPointer (0), (int) up.getNumSamples());
            os->processSamplesDown (block);
        }
        for (int i = 0; i < n; ++i) mono[(size_t) i] *= gateGain[(size_t) i];

        // キャビネット
        {
            float* ch[] = { mono.data() };
            juce::dsp::AudioBlock<float> block (ch, 1, (size_t) n);
            convs[cab]->process (juce::dsp::ProcessContextReplacing<float> (block));
        }

        // リバーブと出力
        const double outTarget = dsp::dbToGain (outputDb.load (std::memory_order_relaxed));
        // 正規化済み IR の補正を含む音量合わせ。IR のエネルギー正規化はサンプルレートで変わるので打ち消す
        const double level = (voice == voiceThrash ? 1.6 : voice == voiceCrunch ? 1.15 : voice >= voiceFuzz ? 1.0 : 6.5) * std::sqrt (48000.0 / sr);
        const double wetTarget = std::pow (knobs[pReverb] / 10.0, 1.5) * 1.1;
        const double echoTarget = 0.06 * echoLevel.load (std::memory_order_relaxed);
        echo.set (0.001 * echoMs.load (std::memory_order_relaxed) * sr, 0.07 * echoRepeat.load (std::memory_order_relaxed), echoMix < 1.0e-4);
        peak = 0;
        for (int i = 0; i < n; ++i)
        {
            outGain += (outTarget - outGain) * 0.002;
            wet += (wetTarget - wet) * 0.002;
            fade = juce::jlimit (0.0, 1.0, fade + fadeStep);
            double dry = mono[(size_t) i] * level * fade, l, r;
            if (! std::isfinite (dry)) dry = 0;
            echoMix += (echoTarget - echoMix) * 0.002;
            dry += echoMix * echo.process (dry);
            reverb.process (dry, l, r);
            outL[i] = (float) limit ((dry + wet * l) * outGain);
            outR[i] = (float) limit ((dry + wet * r) * outGain);
            peak = juce::jmax (peak, std::abs (outL[i]), std::abs (outR[i]));
        }
        raise (outPeak, peak);
    }

    void applyBoost (float* x, int n)
    {
        const double target = 1.8 * boost.load (std::memory_order_relaxed);
        const int b = boostBand.load (std::memory_order_relaxed);
        if (target == 0 && boostDb == 0) return;              // 使わないときは信号に触れない
        if (boostDb != target || band != b)
        {
            boostDb += (target - boostDb) * smoothK;
            if (std::abs (target - boostDb) < 0.01) boostDb = target;
            band = b;
            if (b == 2) boostFilter.highShelf (sr, 1800, boostDb);
            else        boostFilter.peak (sr, b == 0 ? 250 : 800, 0.6, boostDb);
        }
        for (int i = 0; i < n; ++i) x[i] = (float) boostFilter.process (x[i]);
    }

    int wantedVoice() const
    {
        if (amp.load (std::memory_order_relaxed) == ampClean) return voiceClean;
        return thrashVoice.load (std::memory_order_relaxed);
    }

    void takePendingIRs()
    {
        const juce::SpinLock::ScopedTryLockType pl (pendingLock);
        if (! pl.isLocked()) return;
        for (int a = 0; a < numAmps; ++a)
            if (pending[a].ready)
            {
                pending[a].ready = false;
                convs[a]->loadImpulseResponse (std::move (pending[a].buffer), pending[a].rate, juce::dsp::Convolution::Stereo::no,
                                               juce::dsp::Convolution::Trim::no, juce::dsp::Convolution::Normalise::yes);
            }
    }

    /** 0.8 まではそのまま通し、それ以上を 1.0 に向けて丸める */
    static double limit (double x)
    {
        const double a = std::abs (x);
        return a <= 0.8 ? x : std::copysign (0.8 + 0.2 * std::tanh ((a - 0.8) / 0.2), x);
    }

    static void raise (std::atomic<float>& meter, float v)
    {
        if (v > meter.load (std::memory_order_relaxed)) meter.store (v, std::memory_order_relaxed);
    }

    double sr = 48000, smoothK = 1, inGain = 1, outGain = 0.25, wet = 0, fade = 0, echoMix = 0;
    int maxBlockSize = 512, current = ampClean, voice = voiceClean, cab = ampClean, band = -1;
    double boostDb = 0;
    dsp::Biquad boostFilter;
    float knobs[numParams] {};
    AmpVoice voices[numVoices];
    std::unique_ptr<juce::dsp::Oversampling<float>> os;
    std::unique_ptr<juce::dsp::Convolution> convs[numAmps];
    dsp::NoiseGate gate;
    dsp::SpringReverb reverb;
    dsp::TapeEcho echo;
    std::vector<float> mono, gateGain;

    struct PendingIR { juce::AudioBuffer<float> buffer; double rate = 48000; bool ready = false; };
    juce::SpinLock pendingLock;
    PendingIR pending[numAmps];
    juce::CriticalSection irLock;
    juce::AudioBuffer<float> userIr[numAmps];
    double userIrRate[numAmps] {};
};
