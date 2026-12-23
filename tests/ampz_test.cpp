// Ampz: what a player relies on, checked on the real plugin class (no host).
#define GC_PLUGIN_ENTRY(X)
#include "../src/Ampz.cpp"
#include "gz_test.h"

static Rig<Ampz> rig;
static unsigned seed = 1;
static float rnd() { seed = seed * 1664525u + 1013904223u; return (seed >> 8) / 16777216.0f; }

static void feed(int n, float level, double& t)                        // a plucked, slightly noisy tone
{
    for (int i = 0; i < n; ++i)
    {
        const double s = t / rig.rate, u = std::fmod(s, 0.5);
        const float x = level * (float)(std::exp(-5 * u) * (std::sin(2 * 3.14159265 * 110 * s) + 0.4 * std::sin(2 * 3.14159265 * 331 * s))) + level * 0.01f * (rnd() - 0.5f);
        rig.A[i] = x; rig.B[i] = 0.9f * x; t += 1;
    }
}

int main()
{
    char s[200];
    rig.open();
    for (int k = 0; k < 400; ++k) { for (int i = 0; i < 128; ++i) rig.A[i] = rig.B[i] = 0; rig.block(128, {}, true); }
    check(rig.top < 1e-5f, "silence in, silence out");

    // Mix 0 is the input itself, held back by the amp's own few samples
    rig.open(); rig.p->set(kmix, 0); rig.p->set(klevel, 0); rig.p->set(kbend, 0);
    double t = 0; std::vector<float> in, out;
    for (int k = 0; k < 400; ++k) { feed(128, 0.4f, t); in.insert(in.end(), rig.A, rig.A + 128); rig.block(128, {}, true); out.insert(out.end(), rig.L, rig.L + 128); }
    float worst = 0; for (size_t i = 30000; i < out.size(); ++i) worst = std::max(worst, std::fabs(out[i] - in[i - gz::Amp::kLatency]));
    std::snprintf(s, sizeof s, "Mix 0 is the untouched input, %d samples late (error %.6f)", gz::Amp::kLatency, worst); check(worst < 1e-3f, s);

    int bad = 0; double slowest = 0; std::string which, heavy;
    for (int n = 0; n < rig.p->numPrograms(); ++n)
    {
        rig.open(44100, n); t = 0; rig.spent = rig.seconds = 0; double e = 0, dc = 0;
        for (int k = 0; k < 900; ++k) { feed(128, 0.5f, t); rig.block(128, {}, true); for (int i = 0; i < 128; ++i) { e += rig.L[i] * rig.L[i]; dc += rig.L[i]; } }
        const double rms = std::sqrt(e / (900 * 128));
        if (rig.spent / rig.seconds > slowest) { slowest = rig.spent / rig.seconds; heavy = rig.p->programName(n); }
        if (!rig.finite || rig.top > 1 || rms < 0.01 || std::fabs(dc / (900 * 128)) > 0.02) { ++bad; which += std::string(" ") + rig.p->programName(n); }
    }
    std::snprintf(s, sizeof s, "%d programs play and stay in range%s", rig.p->numPrograms(), which.c_str()); check(!bad, s);
    std::printf("     heaviest program %s: %.2f %% of one core of this computer\n", heavy.c_str(), 100 * slowest);

    for (double sr : { 44100.0, 48000.0, 96000.0 })
    {
        rig.open(sr); rig.inside = 0; t = 0;
        for (int k = 0; k < 1200; ++k)
        {
            if (k % 3 == 0) { const int i = (int)(rnd() * kSound); const auto& q = rig.p->param(i); float v = q.min + rnd() * (q.max - q.min); if (q.kind != mpc::Param::Kind::Float) v = std::round(v); rig.p->set(i, v); }
            if (k % 331 == 330) rig.p->setProgram((int)(rnd() * rig.p->numPrograms()));
            const int n = 1 + (int)(rnd() * 511);
            feed(n, k % 100 < 5 ? 4.0f : 0.6f, t); rig.block(n, {}, true);
        }
        std::snprintf(s, sizeof s, "random use at %.0f Hz (peak %.2f)", sr, rig.top); check(rig.finite && rig.top <= 1, s);
        std::snprintf(s, sizeof s, "process() allocates nothing (%ld)", rig.inside); check(!rig.inside, s);
    }
    std::printf(failures ? "%d FAILED\n" : "all passed\n", failures);
    return failures != 0;
}
