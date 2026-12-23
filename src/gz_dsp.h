// gz_dsp.h - small DSP parts shared by Acousticz, Electricz and Ampz: random numbers, biquads, a NEON-friendly FIR
// convolver, an FFT and minimum-phase impulse design, FIR half-band oversampling.
//
// The master copy lives in GreasyCratez-Handbook/shared/guitar/; each plugin carries a copy in src/. Change the master,
// then run `python GreasyCratez-Handbook/shared/guitar/sync.py`. Everything here is our own code.
//
// SPDX-License-Identifier: MIT
#pragma once

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <memory>
#include <mutex>
#include <vector>

namespace gz {

constexpr float kPi = 3.14159265358979f;
constexpr float kTau = 6.28318530717959f;

inline float clampf(float x, float lo, float hi) { return x < hi ? (x > lo ? x : lo) : hi; }   // NaN -> hi
inline float mix(float a, float b, float t) { return a + (b - a) * t; }
inline float dbGain(float db) { return std::pow(10.0f, db * 0.05f); }
inline float midiHz(float n) { return 440.0f * std::exp2((n - 69.0f) * (1.0f / 12.0f)); }
inline int pick(float x, int n) { return std::min(n - 1, std::max(0, (int)(x + 0.5f))); }
inline float onePole(float hz, float fs) { return 1.0f - std::exp(-kTau * std::min(hz, 0.45f * fs) / fs); }

struct Rng
{
    uint32_t s = 0x2545F491u;
    uint32_t next() { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return s; }
    float uni() { return (float)(next() >> 8) * (1.0f / 16777216.0f); }
    float bi() { return uni() * 2.0f - 1.0f; }
};

// Transposed direct form II biquad; RBJ designs.
struct Biquad
{
    float b0 = 1, b1 = 0, b2 = 0, a1 = 0, a2 = 0, z1 = 0, z2 = 0;
    float run(float x)
    {
        const float y = b0 * x + z1;
        z1 = b1 * x - a1 * y + z2;
        z2 = b2 * x - a2 * y;
        return y;
    }
    void clear() { z1 = z2 = 0; }
    void flush() { if (std::fabs(z1) < 1e-18f) z1 = 0; if (std::fabs(z2) < 1e-18f) z2 = 0; }
    void put(double B0, double B1, double B2, double A0, double A1, double A2)
    {
        const double k = 1.0 / A0;
        b0 = (float)(B0 * k); b1 = (float)(B1 * k); b2 = (float)(B2 * k); a1 = (float)(A1 * k); a2 = (float)(A2 * k);
    }
    static void wc(double f, double q, double fs, double& c, double& al)
    {
        const double w = 2.0 * 3.14159265358979 * std::min(std::max(f, 5.0), 0.47 * fs) / fs;
        c = std::cos(w); al = std::sin(w) / (2.0 * std::max(q, 0.05));
    }
    void lp(double f, double q, double fs) { double c, a; wc(f, q, fs, c, a); put((1 - c) / 2, 1 - c, (1 - c) / 2, 1 + a, -2 * c, 1 - a); }
    void hp(double f, double q, double fs) { double c, a; wc(f, q, fs, c, a); put((1 + c) / 2, -1 - c, (1 + c) / 2, 1 + a, -2 * c, 1 - a); }
    void bp(double f, double q, double fs) { double c, a; wc(f, q, fs, c, a); put(a, 0, -a, 1 + a, -2 * c, 1 - a); }   // unit peak
    void peak(double f, double q, double db, double fs)
    {
        double c, a; wc(f, q, fs, c, a); const double A = std::pow(10.0, db / 40.0);
        put(1 + a * A, -2 * c, 1 - a * A, 1 + a / A, -2 * c, 1 - a / A);
    }
    void lowShelf(double f, double db, double fs)
    {
        double c, a; wc(f, 0.707, fs, c, a); const double A = std::pow(10.0, db / 40.0), r = 2 * std::sqrt(A) * a;
        put(A * ((A + 1) - (A - 1) * c + r), 2 * A * ((A - 1) - (A + 1) * c), A * ((A + 1) - (A - 1) * c - r),
            (A + 1) + (A - 1) * c + r, -2 * ((A - 1) + (A + 1) * c), (A + 1) + (A - 1) * c - r);
    }
    void highShelf(double f, double db, double fs)
    {
        double c, a; wc(f, 0.707, fs, c, a); const double A = std::pow(10.0, db / 40.0), r = 2 * std::sqrt(A) * a;
        put(A * ((A + 1) + (A - 1) * c + r), -2 * A * ((A - 1) + (A + 1) * c), A * ((A + 1) + (A - 1) * c - r),
            (A + 1) - (A - 1) * c + r, 2 * ((A - 1) - (A + 1) * c), (A + 1) - (A - 1) * c - r);
    }
    // a decaying mode: impulse response = r^n sin(w n), so its steady peak gain is about g / sin(w): low modes come out louder
    void mode(double f, double q, double g, double fs)
    {
        const double w = 2.0 * 3.14159265358979 * std::min(f, 0.45 * fs) / fs, r = std::exp(-w / (2.0 * q));
        b0 = 0; b1 = (float)(g * (1.0 - r * r)); b2 = 0; a1 = (float)(-2.0 * r * std::cos(w)); a2 = (float)(r * r);
    }
};

// ---- FIR convolver: up to kMax taps, one input, one or two outputs (two microphones on one loudspeaker) -----------------
typedef float V4 __attribute__((vector_size(16)));
inline V4 load4(const float* p) { V4 v; std::memcpy(&v, p, 16); return v; }
inline float sum4(V4 v) { return v[0] + v[1] + v[2] + v[3]; }

struct Impulse                  // taps stored reversed, so the newest input meets h[0]
{
    static constexpr int kMax = 1024;
    int taps = 0;
    alignas(16) float l[kMax] = {}, r[kMax] = {};
};

class FirHistory
{
public:
    void clear() { std::memset(x_, 0, sizeof x_); w_ = 0; }
    void push(float v) { w_ = (w_ + 1) & (N - 1); x_[w_] = v; x_[w_ + N] = v; }
    void stereo(const Impulse& h, float& outL, float& outR) const
    {
        const float* x = x_ + w_ + N + 1 - h.taps;
        V4 a = {}, b = {}, c = {}, d = {};
        for (int i = 0; i < h.taps; i += 8)
        {
            const V4 p = load4(x + i), q = load4(x + i + 4);
            a += p * load4(h.l + i); b += p * load4(h.r + i);
            c += q * load4(h.l + i + 4); d += q * load4(h.r + i + 4);
        }
        outL = sum4(a + c); outR = sum4(b + d);
    }
    float mono(const Impulse& h, bool right) const
    {
        const float* x = x_ + w_ + N + 1 - h.taps;
        const float* t = right ? h.r : h.l;
        V4 a = {}, c = {};
        for (int i = 0; i < h.taps; i += 8) { a += load4(x + i) * load4(t + i); c += load4(x + i + 4) * load4(t + i + 4); }
        return sum4(a + c);
    }

private:
    static constexpr int N = Impulse::kMax;
    alignas(16) float x_[2 * N] = {};
    int w_ = 0;
};

// ---- offline helpers (constructor / prepare only) -------------------------------------------------------------------
inline void fft(std::vector<double>& re, std::vector<double>& im, bool inverse)
{
    const int n = (int)re.size();
    for (int i = 1, j = 0; i < n; ++i)
    {
        int bit = n >> 1;
        for (; j & bit; bit >>= 1) j ^= bit;
        j |= bit;
        if (i < j) { std::swap(re[i], re[j]); std::swap(im[i], im[j]); }
    }
    for (int len = 2; len <= n; len <<= 1)
    {
        const double a = (inverse ? 1 : -1) * 2.0 * 3.14159265358979323846 / len, cr = std::cos(a), ci = std::sin(a);
        for (int i = 0; i < n; i += len)
        {
            double wr = 1, wi = 0;
            for (int k = 0; k < len / 2; ++k)
            {
                const int p = i + k, q = p + len / 2;
                const double xr = re[q] * wr - im[q] * wi, xi = re[q] * wi + im[q] * wr;
                re[q] = re[p] - xr; im[q] = im[p] - xi; re[p] += xr; im[p] += xi;
                const double t = wr * cr - wi * ci; wi = wr * ci + wi * cr; wr = t;
            }
        }
    }
    if (inverse) for (int i = 0; i < n; ++i) { re[i] /= n; im[i] /= n; }
}

// Minimum-phase impulse of a magnitude curve given in dB at every FFT bin 0..n/2.
inline std::vector<double> minimumPhase(const std::vector<double>& db)
{
    const int half = (int)db.size() - 1, n = half * 2;
    std::vector<double> re((size_t)n), im((size_t)n, 0.0);
    for (int i = 0; i <= half; ++i) { const double v = db[(size_t)i] * 0.11512925464970228; re[(size_t)i] = v; if (i && i < half) re[(size_t)(n - i)] = v; }
    fft(re, im, true);
    for (int i = 1; i < half; ++i) { re[(size_t)i] *= 2; re[(size_t)(n - i)] = 0; }
    std::fill(im.begin(), im.end(), 0.0);
    fft(re, im, false);
    for (int i = 0; i < n; ++i) { const double m = std::exp(re[(size_t)i]), a = im[(size_t)i]; re[(size_t)i] = m * std::cos(a); im[(size_t)i] = m * std::sin(a); }
    fft(re, im, true);
    return re;
}

// ---- 4x oversampling with two linear-phase half-band FIRs -------------------------------------------------------------
template <int Pairs>
struct HalfBand                 // 4 * Pairs - 1 taps, every other one zero
{
    float c[Pairs];
    explicit HalfBand(double beta)
    {
        const int M = 2 * Pairs - 1;
        auto i0 = [](double x) { double s = 1, t = 1; for (int k = 1; k < 30; ++k) { t *= (x / (2 * k)) * (x / (2 * k)); s += t; } return s; };
        double sum = 0;
        for (int k = 0; k < Pairs; ++k)
        {
            const int m = 2 * k + 1;
            const double u = (double)m / (M + 1);
            const double v = std::sin(3.14159265358979 * m / 2) / (3.14159265358979 * m) * i0(beta * std::sqrt(1 - u * u)) / i0(beta);
            c[k] = (float)v; sum += 2 * v;
        }
        for (float& v : c) v *= (float)(0.5 / sum);
    }
};

template <int Pairs>
struct Up2
{
    float x[2 * Pairs] = {};
    void clear() { std::fill(std::begin(x), std::end(x), 0.0f); }
    void run(const HalfBand<Pairs>& h, float in, float& a, float& b)
    {
        for (int i = 2 * Pairs - 1; i > 0; --i) x[i] = x[i - 1];
        x[0] = in;
        float s = 0;
        for (int k = 0; k < Pairs; ++k) s += h.c[k] * (x[Pairs - 1 - k] + x[Pairs + k]);
        a = 2.0f * s; b = x[Pairs - 1];
    }
};
template <int Pairs>
struct Down2
{
    float x[2 * Pairs] = {}, m[Pairs] = {};
    void clear() { std::fill(std::begin(x), std::end(x), 0.0f); std::fill(std::begin(m), std::end(m), 0.0f); }
    float run(const HalfBand<Pairs>& h, float a, float b)
    {
        for (int i = 2 * Pairs - 1; i > 0; --i) x[i] = x[i - 1];
        x[0] = b;
        float s = 0;
        for (int k = 0; k < Pairs; ++k) s += h.c[k] * (x[Pairs - 1 - k] + x[Pairs + k]);
        for (int i = Pairs - 1; i > 0; --i) m[i] = m[i - 1];
        m[0] = a;
        return s + 0.5f * m[Pairs - 1];
    }
};

}  // namespace gz
