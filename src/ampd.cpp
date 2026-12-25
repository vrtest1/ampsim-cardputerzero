// AmpSim の音声プログラム（CardputerZero 用）。
// USB の音を止めるたびに dwc2 のチャンネルが 1 本ずつ失われるため、ストリームは一度開いたら終了まで止めない。
// 音切れ時も prepare し直さず、読み書き位置だけを合わせ直す。
#include "AmpEngine.h"
#include "alsa_min.h"
#include "Tuner.h"
#include <csignal>
#include <ctime>
#include <cstdio>
#include <iostream>
#include <sstream>
#include <thread>
#include <sys/mman.h>
#include <sched.h>
#include <unistd.h>
#include <pthread.h>

static std::atomic<bool> quit { false };
static void onSignal (int) { quit = true; }
#define CK(x) do { const int e_ = (int) (x); if (e_ < 0) { fprintf (stderr, "error %s: %s\n", #x, snd_strerror (e_)); return false; } } while (0)

static constexpr uframes B = 64;

/** 機器に合わせた音声形式。チャンネルは 2 に近いものを選び、入力は In 1、出力は 1・2 を使う */
struct Stream
{
    snd_pcm_t* p = nullptr; int bytes = 4; bool s24in32 = false; unsigned channels = 2; uframes period = B, ring = 1024;
    std::vector<unsigned char> buf;

    float get (uframes i) const
    {
        const unsigned char* q = buf.data() + i * channels * (unsigned) bytes; juce::uint32 v = 0;
        if (bytes == 2) v = (juce::uint32) q[0] << 16 | (juce::uint32) q[1] << 24;
        else if (bytes == 3 || s24in32) v = (juce::uint32) q[0] << 8 | (juce::uint32) q[1] << 16 | (juce::uint32) q[2] << 24;
        else std::memcpy (&v, q, 4);
        return (float) ((int) v / 2147483648.0);
    }
    void put (uframes i, unsigned ch, double x)
    {
        if (ch >= channels) return;
        unsigned char* q = buf.data() + (i * channels + ch) * (unsigned) bytes;
        const int v = (int) (juce::jlimit (-1.0, 0.9999999, x) * 2147483647.0);
        if (s24in32) { const int w = v >> 8; std::memcpy (q, &w, 4); }
        else for (int k = 0; k < bytes; ++k) q[k] = (unsigned char) ((juce::uint32) v >> (8 * (4 - bytes + k)));
    }
};

static bool configure (Stream& st, bool playback)
{
    snd_pcm_t* p = st.p;
    snd_pcm_hw_params_t* h; snd_pcm_hw_params_malloc (&h);
    CK (snd_pcm_hw_params_any (p, h));
    CK (snd_pcm_hw_params_set_access (p, h, 3));       // RW_INTERLEAVED
    struct F { int id, bytes; bool s24; }; int chosen = -1;
    for (const F f : { F { 10, 4, false }, F { 32, 3, false }, F { 6, 4, true }, F { 2, 2, false } })   // S32_LE, S24_3LE, S24_LE, S16_LE
        if (chosen < 0 && snd_pcm_hw_params_test_format (p, h, f.id) == 0) { chosen = f.id; st.bytes = f.bytes; st.s24in32 = f.s24; }
    if (chosen < 0) { fprintf (stderr, "error unsupported sample format\n"); return false; }
    CK (snd_pcm_hw_params_set_format (p, h, chosen));
    CK (snd_pcm_hw_params_set_channels_near (p, h, &st.channels));
    CK (snd_pcm_hw_params_set_rate (p, h, 48000, 0));
    CK (snd_pcm_hw_params_set_period_size_near (p, h, &st.period, nullptr));
    CK (snd_pcm_hw_params_set_buffer_size_near (p, h, &st.ring));
    CK (snd_pcm_hw_params (p, h));
    snd_pcm_hw_params_free (h);
    snd_pcm_sw_params_t* s; uframes boundary = 0; snd_pcm_sw_params_malloc (&s);
    CK (snd_pcm_sw_params_current (p, s));
    CK (snd_pcm_sw_params_get_boundary (s, &boundary));
    CK (snd_pcm_sw_params_set_avail_min (p, s, B));
    CK (snd_pcm_sw_params_set_start_threshold (p, s, boundary));
    CK (snd_pcm_sw_params_set_stop_threshold (p, s, boundary));   // 音切れでも止めない
    if (playback) { CK (snd_pcm_sw_params_set_silence_threshold (p, s, 0)); CK (snd_pcm_sw_params_set_silence_size (p, s, boundary)); }
    CK (snd_pcm_sw_params (p, s));
    snd_pcm_sw_params_free (s);
    st.buf.assign (st.ring * st.channels * (unsigned) st.bytes, 0);
    printf ("%s format %d channels %u period %lu buffer %lu\n", playback ? "playback" : "capture", chosen, st.channels, st.period, st.ring);
    return true;
}

static AmpEngine engines[2];               // 0: 4 倍、1: 8 倍
static std::atomic<int> engineIndex { 1 }, targetPeriods { 3 }, glitches { 0 }, lates { 0 };
static std::atomic<bool> mute { false }, dead { false }, clipped { false };
// チューナー用に生の入力をためる輪。音の処理が書き、チューナーのスレッドが読む
static constexpr unsigned HIST = 1u << 15;
static std::atomic<float> history[HIST];
static std::atomic<unsigned> historyPos { 0 };
static std::atomic<bool> tunerOn { false };
static std::atomic<float> sentPeak { 0.0f };          // 消音をかけたあとの、実際に送り出す音の大きさ（メーター用）
static std::atomic<float> loadMean { 0 }, loadMax { 0 };

// 音切れの記録。音の処理はここに書くだけで、表示は main が行う（音の処理からパイプに書くと待たされうる）
struct Event { long block; float gap, read, dsp, out; int queued; bool glitch; };
static constexpr unsigned EVENTS = 64;
static Event events[EVENTS];
static std::atomic<unsigned> eventPos { 0 };

static bool audioLoop (const char* dev)
{
    Stream cap, play;
    CK (snd_pcm_open (&cap.p, dev, 1, 0)); CK (snd_pcm_open (&play.p, dev, 0, 0));
    if (! configure (cap, false) || ! configure (play, true)) return false;
    snd_pcm_t *c = cap.p, *p = play.p;
    const uframes RING = play.ring;
    const std::vector<unsigned char> zero (play.buf.size(), 0);
    // 機器の単位が 64 サンプルより大きいときは、その分だけ多めにためる
    const int least = (int) ((std::max (cap.period, play.period) + B - 1) / B) + 1;
    if (targetPeriods < least) targetPeriods = least;
    std::vector<float> in (B), l (B), r (B);
    CK (snd_pcm_prepare (c)); CK (snd_pcm_prepare (p));
    CK (snd_pcm_writei (p, zero.data(), B * (uframes) targetPeriods.load()));
    CK (snd_pcm_start (p)); CK (snd_pcm_start (c));

    int cur = engineIndex; double fade = 0, sum = 0, mx = 0; int count = 0, target = targetPeriods; long blocks = 0;
    const double step = 1.0 / (0.01 * 48000);
    using Clock = std::chrono::steady_clock;
    const auto usec = [] (Clock::duration d) { return std::chrono::duration<float, std::micro> (d).count(); };
    auto tEnd = Clock::now(); Event worst {};           // 直前 16 ブロックでの各段階の最大（音切れは少し前の遅れが原因のため）
    const auto note = [&] (bool glitch, int queued)
    {
        const unsigned e = eventPos.load (std::memory_order_relaxed);
        events[e % EVENTS] = { blocks, worst.gap, worst.read, worst.dsp, worst.out, queued, glitch };
        eventPos.store (e + 1, std::memory_order_release);
    };
    while (true)
    {
        const int w = snd_pcm_wait (c, 1000);
        if (w <= 0) { fprintf (stderr, "error capture stalled: %s\n", w == 0 ? "timeout" : snd_strerror (w)); dead = true; break; }
        sframes av = snd_pcm_avail (c);
        if (av < 0) { fprintf (stderr, "error capture: %s\n", snd_strerror ((int) av)); dead = true; break; }
        if (av < (sframes) B) continue;
        const auto t0 = Clock::now();
        if (blocks % 16 == 0) worst = {};
        worst.gap = std::max (worst.gap, usec (t0 - tEnd));
        if (av > (sframes) (6 * B)) snd_pcm_forward (c, (uframes) (av / (sframes) B - 1) * B);   // 大きく遅れたら古い入力を捨てる
        const sframes got = snd_pcm_readi (c, cap.buf.data(), B);
        if (got != (sframes) B) { fprintf (stderr, "error read: %ld\n", got); dead = true; break; }
        for (uframes i = 0; i < B; ++i) { in[i] = cap.get (i); if (std::abs (in[i]) > 0.989f) clipped = true; }   // In 1。-0.1dB で機器側の割れとみなす

        const auto t1 = Clock::now();
        {
            const unsigned h = historyPos.load (std::memory_order_relaxed);
            for (uframes i = 0; i < B; ++i) history[(h + i) & (HIST - 1)].store (in[i], std::memory_order_relaxed);
            historyPos.store (h + (unsigned) B, std::memory_order_release);
        }
        engines[cur].process (in.data(), l.data(), r.data(), (int) B);

        const bool warming = blocks < 1500;            // 最初の 2 秒は起動処理と重なるので消音し、音切れに数えない
        const bool closing = warming || quit || mute || engineIndex != cur;
        float peak = 0;
        for (uframes i = 0; i < B; ++i)
        {
            fade = juce::jlimit (0.0, 1.0, fade + (closing ? -step : step));
            play.put (i, 0, l[i] * fade); play.put (i, 1, r[i] * fade);
            peak = std::max ({ peak, std::abs (l[i] * (float) fade), std::abs (r[i] * (float) fade) });
        }
        if (peak > sentPeak.load (std::memory_order_relaxed)) sentPeak = peak;
        const auto t2 = Clock::now();
        worst.read = std::max (worst.read, usec (t1 - t0)); worst.dsp = std::max (worst.dsp, usec (t2 - t1));
        // 出力側にたまっている量。負なら音切れ
        sframes pav = snd_pcm_avail (p);
        if (pav < 0) { fprintf (stderr, "error playback: %s\n", snd_strerror ((int) pav)); dead = true; break; }
        sframes queued = (sframes) RING - pav;
        const int wantT = targetPeriods;
        if (queued < 0)
        {
            if (! warming) ++glitches;
            snd_pcm_forward (p, (uframes) (-queued) + (uframes) (wantT - 1) * B);
            if (! warming) note (true, (int) queued);
        }
        else if (wantT > target) snd_pcm_writei (p, zero.data(), (uframes) (wantT - target) * B);
        else if (queued > (sframes) ((wantT + 1) * B)) { target = wantT; continue; }   // たまりすぎ: 1 ブロック捨てて遅延を戻す
        target = wantT;
        if (snd_pcm_writei (p, play.buf.data(), B) < 0) { fprintf (stderr, "error write\n"); dead = true; break; }

        tEnd = Clock::now(); worst.out = std::max (worst.out, usec (tEnd - t2));
        const double us = usec (tEnd - t0);
        const double load = us / (B / 0.048);
        sum += load; mx = std::max (mx, load); ++blocks;
        if (load > 1 && ! warming) ++lates;
        if (++count == 750) { loadMean = (float) (sum / count); loadMax = (float) mx; sum = mx = 0; count = 0; }
        if (fade <= 0 && engineIndex != cur) cur = engineIndex;
        if (fade <= 0 && quit) break;
    }
    snd_pcm_drop (p); snd_pcm_drop (c); snd_pcm_close (p); snd_pcm_close (c);
    return ! dead;
}

static void setAll (int a, int p, float v) { for (auto& e : engines) e.params[a][p] = v; }

static void command (const std::string& line)
{
    std::istringstream s (line); std::string k; s >> k;
    if (k == "preset")          // 0 = Clean, 1..4 = KK / Angus / JIMI / Van, 5 = Thrash
    {
        int n = 0; s >> n; n = juce::jlimit (0, 5, n);
        const int a = n == 0 ? ampClean : ampThrash;
        for (int p = 0; p < numParams; ++p) setAll (a, p, n >= 1 && n <= 4 ? presets[n - 1].knobs[p] : paramDefaults[a][p]);
        for (auto& e : engines) { e.thrashVoice = n >= 1 && n <= 4 ? presets[n - 1].voice : voiceThrash; e.amp = a; }
        for (auto& e : engines) { e.cabinet = a; e.boost = 0; e.boostBand = 1; e.echoLevel = n == 4 ? 4.0f : 0.0f; e.echoMs = 300; e.echoRepeat = 4; }
    }
    else if (k == "voice")      // 回路だけを選ぶ: 0 = Clean、1 = Thrash、2 = Angus、3 = JIMI、4 = Van
    {
        int v = 0; s >> v; v = juce::jlimit (0, (int) numVoices - 1, v);
        for (auto& e : engines) { if (v > 0) e.thrashVoice = v; e.amp = v == 0 ? ampClean : ampThrash; }
    }
    else if (k == "cab")     { int v = 0; s >> v; for (auto& e : engines) e.cabinet = juce::jlimit (0, 1, v); }
    else if (k == "boost")   { float v = 0; int b = 1; s >> v >> b; for (auto& e : engines) { e.boostBand = juce::jlimit (0, 2, b); e.boost = juce::jlimit (0.0f, 10.0f, v); } }
    else if (k == "echo")    // echo 量 間隔(ms) 繰り返し
    {
        float v = 0, ms = 300, rep = 4; s >> v >> ms >> rep;
        for (auto& e : engines) { e.echoMs = juce::jlimit (50.0f, 780.0f, ms); e.echoRepeat = juce::jlimit (0.0f, 10.0f, rep); e.echoLevel = juce::jlimit (0.0f, 10.0f, v); }
    }
    else if (k == "set")        // set gain 6.5
    {
        std::string name; float v = 0; s >> name >> v; if (! s) { printf ("bad\n"); return; }
        for (int p = 0; p < numParams; ++p)
            if (juce::String (paramNames[p]).equalsIgnoreCase (juce::String (name))) setAll (engines[0].amp, p, juce::jlimit (0.0f, 10.0f, v));
    }
    else if (k == "in")   { float v = 0; s >> v; for (auto& e : engines) e.inputDb = juce::jlimit (-24.0f, 36.0f, v); }
    else if (k == "out")  { float v = -30; s >> v; for (auto& e : engines) e.outputDb = juce::jlimit (-60.0f, 0.0f, v); }
    else if (k == "os")   { int v = 8; s >> v; engineIndex = v == 4 ? 0 : 1; }
    else if (k == "buf")  { int v = 3; s >> v; targetPeriods = juce::jlimit (2, 8, v); }
    else if (k == "mute") { int v = 1; s >> v; mute = v != 0; }
    else if (k == "tuner") { int v = 1; s >> v; tunerOn = v != 0; }
    else if (k == "quit") quit = true;
    else { printf ("bad\n"); return; }
    printf ("ok %s\n", line.c_str());
}

int main (int argc, char** argv)
{
    const char* dev = "hw:CARD=S24c"; bool meter = false;   // --meter: 画面用に毎秒 10 回レベルを出す
    for (int i = 1; i < argc; ++i) { if (std::string (argv[i]) == "--meter") meter = true; else dev = argv[i]; }
    setvbuf (stdout, nullptr, _IOLBF, 0);
    signal (SIGTERM, onSignal); signal (SIGINT, onSignal); signal (SIGHUP, onSignal); signal (SIGPIPE, SIG_IGN);
    for (int i = 0; i < 2; ++i) { engines[i].osFactor = i ? 3 : 2; engines[i].outputDb = -30.0f; engines[i].prepare (48000, (int) B); }
    command ("preset 0");
    // IR の読み込み（別スレッド）と切り替えを、音を出す前に終わらせる
    std::vector<float> x (B), l (B), r (B); juce::Random rnd (1);
    for (int i = 0; i < 400; ++i)
        for (auto& e : engines)
        {
            e.amp = i / 100 % 2 ? ampThrash : ampClean; e.cabinet = e.amp.load();
            for (auto& v : x) v = 0.01f * (rnd.nextFloat() - 0.5f);
            e.process (x.data(), l.data(), r.data(), (int) B);
            if (i % 4 == 0) std::this_thread::sleep_for (std::chrono::milliseconds (1));
        }
    for (auto& e : engines) { e.amp = ampClean; e.cabinet = ampClean; e.inPeak = 0; e.outPeak = 0; }
    if (mlockall (MCL_CURRENT | MCL_FUTURE) != 0) perror ("mlockall");

    std::thread audio ([dev] {
        cpu_set_t set; CPU_ZERO (&set); CPU_SET (3, &set); pthread_setaffinity_np (pthread_self(), sizeof set, &set);
        sched_param sp {}; sp.sched_priority = 70;
        if (const int e = pthread_setschedparam (pthread_self(), SCHED_FIFO, &sp)) fprintf (stderr, "no realtime priority: %s\n", strerror (e));
        if (! audioLoop (dev)) dead = true;
        quit = true;
    });
    std::thread input ([] { std::string line; while (std::getline (std::cin, line)) if (! line.empty()) command (line); quit = true; });
    input.detach();
    std::thread tuner ([]        // 毎秒約 12 回、"t 周波数"（なければ 0）を出す。音の処理とは別のコアで動かす
    {
        cpu_set_t set; CPU_ZERO (&set); for (int i = 0; i < 3; ++i) CPU_SET (i, &set);
        pthread_setaffinity_np (pthread_self(), sizeof set, &set);
        Tuner t; std::vector<float> x ((size_t) Tuner::N);
        while (! quit)
        {
            std::this_thread::sleep_for (std::chrono::milliseconds (80));
            if (! tunerOn) continue;
            const unsigned h = historyPos.load (std::memory_order_acquire) - (unsigned) Tuner::N;
            for (unsigned i = 0; i < (unsigned) Tuner::N; ++i) x[i] = history[(h + i) & (HIST - 1)].load (std::memory_order_relaxed);
            printf ("t %.3f\n", t.detect (x.data()));
        }
    });
    tuner.detach();
    printf ("ready\n");
    const auto db = [] (float v) { return 20 * std::log10 (v + 1e-6f); };
    unsigned shown = 0;
    for (int n = 0; ! quit; ++n)
    {
        std::this_thread::sleep_for (std::chrono::milliseconds (100));
        for (const unsigned e = eventPos.load (std::memory_order_acquire); shown != e; ++shown)
        {
            const Event v = events[shown % EVENTS]; const auto now = std::time (nullptr); char clock[16];
            std::strftime (clock, sizeof clock, "%H:%M:%S", std::localtime (&now));
            printf ("glitch %s block %ld (%.1fs) wait %.2f read %.2f dsp %.2f write %.2f ms queued %d late %d\n", clock, v.block, v.block * B / 48000.0,
                    v.gap / 1000, v.read / 1000, v.dsp / 1000, v.out / 1000, v.queued, lates.load());
        }
        if (meter)
        {
            auto& e = engines[engineIndex];
            printf ("m %.1f %.1f %d %.0f %d\n", db (e.inPeak.exchange (0)), db (sentPeak.exchange (0)), (int) clipped.exchange (false), 100 * loadMean, glitches.load());
        }
        else if (n % 10 == 9)
        {
            auto& e = engines[engineIndex];
            printf ("st in %.1f out %.1f load %.0f max %.0f glitch %d late %d\n", db (e.inPeak.exchange (0)), db (sentPeak.exchange (0)),
                    100 * loadMean, 100 * loadMax, glitches.load(), lates.load());
        }
    }
    audio.join();
    printf ("bye\n"); fflush (stdout);
    _exit (dead ? 1 : 0);
}
