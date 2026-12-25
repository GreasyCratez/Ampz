// gz_amp.h - guitar amplifiers and loudspeaker cabinets, shared by Ampz (the effect) and Electricz (the instrument).
//
// The amplifier, per sample at twice the sample rate:
//   input -> triode stages -> tone stack -> (more stages) -> power amp with sagging supply -> transformer
//   * a triode stage is a 12AX7 with its real resistors: Koren's published triode equation solved against the load line
//     once, into a table (volts in, volts out). Between stages sit the coupling capacitor (high-pass), the grid's stray
//     capacitance (low-pass) and the bias shift that a driven grid leaves on that capacitor (the "blocking" squash).
//   * the tone stack is the passive treble / middle / bass network itself: Yeh and Smith's published transfer function
//     with the component values read off the schematics, so the three knobs lean on each other as they do in life.
//   * the power amp is two halves of a push-pull pair (or one valve, or a transistor amp), its supply dropping as it works.
// The cabinet: a resonant high-pass (cone and box), a minimum-phase impulse computed from a drawn response curve plus cone
// break-up, heard by two microphones, then the box's own ringing modes, and for the odd ones something that moves.
// No captured impulse responses, no samples, no code from other projects.
//
// SPDX-License-Identifier: MIT
#pragma once

#include "gz_dsp.h"

namespace gz {

// ---- valves ------------------------------------------------------------------------------------------------------------
struct Curves
{
    static constexpr int N = 2048;
    static constexpr float kVin = 12.0f, kPin = 4.0f;             // table ranges: volts at a grid, normalised drive
    float tri[4][N + 1];                                           // stage curves: standard, warm, cold clipper, starved
    float pow_[5][N + 1];                                          // 6L6, EL34, EL84, single-ended, transistor

    static double plateCurrent(double vg, double vp)               // Koren 1996, 12AX7
    {
        const double mu = 100, ex = 1.4, kg = 1060, kp = 600, kvb = 300;
        const double e = vp / kp * std::log1p(std::exp(std::min(60.0, kp * (1 / mu + vg / std::sqrt(kvb + vp * vp)))));
        return e > 0 ? 2 * std::pow(e, ex) / kg : 0;
    }
    static double plate(double vg, double B, double Rp)            // the plate voltage where valve and load line agree
    {
        double lo = 0, hi = B;
        for (int i = 0; i < 36; ++i) { const double v = 0.5 * (lo + hi); (B - v) / Rp > plateCurrent(vg, v) ? lo = v : hi = v; }
        return 0.5 * (lo + hi);
    }
    static double half(double u)                                   // one side of the output pair
    {
        if (u <= 0) return 0;
        const double i = std::pow(u, 1.45);
        return i / std::pow(1 + std::pow(i, 3.0), 1 / 3.0);
    }
    Curves()
    {
        static const double kRp[4] = { 100e3, 100e3, 100e3, 220e3 }, kRk[4] = { 1500, 820, 10000, 2700 }, kB[4] = { 290, 310, 300, 60 };
        for (int t = 0; t < 4; ++t)
        {
            double vk = 1;                                         // operating point: the cathode resistor biases the grid
            for (int i = 0; i < 60; ++i) vk += 0.4 * (plateCurrent(-vk, plate(-vk, kB[t], kRp[t])) * kRk[t] - vk);
            const double v0 = plate(-vk, kB[t], kRp[t]);
            for (int i = 0; i <= N; ++i)
            {
                const double vin = (2.0 * i / N - 1) * kVin;
                double vg = vin - vk;
                if (vg > 0) vg = 0.42 * std::log1p(vg / 0.42) * 0.55;   // the grid conducts and loads the stage before it
                tri[t][i] = (float)(plate(vg, kB[t], kRp[t]) - v0);      // inverting, as a real stage is
            }
        }
        static const double kBias[4] = { 0.30, 0.24, 0.62, 0.85 };
        for (int t = 0; t < 5; ++t)
        {
            for (int i = 0; i <= N; ++i)
            {
                const double x = (2.0 * i / N - 1) * kPin;
                pow_[t][i] = (float)(t < 3 ? half(x + kBias[t]) - half(kBias[t] - x)
                                     : t == 3 ? half(x + kBias[3]) - half(kBias[3])
                                              : x / std::pow(1 + std::pow(std::fabs(x), 9.0), 1 / 9.0));
            }
            const float slope = (pow_[t][N / 2 + 20] - pow_[t][N / 2 - 20]) / (40 * 2 * kPin / N);
            for (int i = 0; i <= N; ++i) pow_[t][i] /= slope;
        }
    }
    static float read(const float* t, float x, float range)
    {
        const float p = (clampf(x, -range * 0.999f, range * 0.999f) + range) * ((float)N / (2 * range));
        const int i = (int)p;
        return t[i] + (p - (float)i) * (t[i + 1] - t[i]);
    }
};
inline const Curves& curves() { static const Curves c; return c; }

// ---- the amplifiers ------------------------------------------------------------------------------------------------------
struct AmpModel
{
    const char* name;
    double r1, r2, r3, r4, c1, c2, c3;      // tone stack: treble pot, bass pot, middle pot, slope resistor, three capacitors
    int stages, stackAfter;                 // the stack sits after this many stages
    int curve[4];
    float level[4];                         // attenuation in front of each stage (stage 2 also has the Gain knob)
    float hp[4], lp[4];                     // coupling and stray capacitance, Hz
    float bright;                           // treble that slips past the Gain pot when it is turned down
    int power;
    float drive, sag, bump, rise;           // into the power amp; supply sag; loudspeaker hum and rise (dB): less feedback, more
};

constexpr int kAmps = 10;
inline const AmpModel& ampModel(int i)
{
    static const AmpModel m[kAmps] = {
        { "Tweed", 250e3, 1e6, 25e3, 56e3, 250e-12, 20e-9, 20e-9, 2, 2, { 1, 0, 0, 0 }, { 1, 0.5f, 0, 0 },
          { 20, 40, 0, 0 }, { 9000, 9000, 0, 0 }, 0.25f, 0, 0.055f, 0.55f, 4, 2 },
        { "Black Panel", 250e3, 250e3, 10e3, 100e3, 120e-12, 100e-9, 47e-9, 3, 1, { 0, 1, 0, 0 }, { 1, 1.0f, 0.045f, 0 },
          { 25, 30, 40, 0 }, { 14000, 12000, 12000, 0 }, 0.6f, 0, 0.055f, 0.22f, 3, 2 },
        { "Chime", 1e6, 1e6, 10e3, 100e3, 50e-12, 22e-9, 22e-9, 2, 2, { 0, 0, 0, 0 }, { 1, 0.6f, 0, 0 },
          { 70, 50, 0, 0 }, { 15000, 14000, 0, 0 }, 0.7f, 2, 0.060f, 0.45f, 5, 5 },
        { "Plexi", 250e3, 1e6, 25e3, 33e3, 500e-12, 22e-9, 22e-9, 3, 3, { 1, 0, 0, 0 }, { 1, 0.7f, 0.05f, 0 },
          { 90, 60, 30, 0 }, { 12000, 11000, 11000, 0 }, 0.7f, 1, 0.050f, 0.38f, 4, 3 },
        { "Brit Lead", 220e3, 1e6, 22e3, 33e3, 470e-12, 22e-9, 22e-9, 3, 3, { 1, 2, 0, 0 }, { 1, 1.0f, 0.075f, 0 },
          { 130, 90, 40, 0 }, { 11000, 9000, 10000, 0 }, 0.9f, 1, 0.050f, 0.28f, 4, 4 },
        { "Modern", 250e3, 1e6, 25e3, 47e3, 470e-12, 20e-9, 20e-9, 4, 4, { 0, 1, 2, 0 }, { 1, 1.0f, 0.12f, 0.10f },
          { 60, 110, 80, 30 }, { 11000, 9000, 7000, 9000 }, 0.5f, 0, 0.045f, 0.18f, 6, 5 },
        { "Jazz Clean", 250e3, 250e3, 10e3, 41e3, 240e-12, 33e-9, 82e-9, 1, 1, { 3, 0, 0, 0 }, { 0, 1, 0, 0 },
          { 20, 20, 0, 0 }, { 18000, 18000, 0, 0 }, 0.3f, 4, 0.10f, 0.0f, 0, 1 },
        { "Tiny Tube", 250e3, 250e3, 10e3, 100e3, 250e-12, 100e-9, 47e-9, 2, 1, { 0, 0, 0, 0 }, { 1, 0.9f, 0, 0 },
          { 60, 80, 0, 0 }, { 9000, 8000, 0, 0 }, 0.3f, 3, 0.045f, 0.7f, 5, 2 },
        { "Dying 9 Volt", 250e3, 1e6, 25e3, 56e3, 250e-12, 20e-9, 20e-9, 3, 3, { 3, 3, 3, 0 }, { 1, 0.9f, 0.25f, 0 },
          { 150, 180, 120, 0 }, { 6000, 6000, 5000, 0 }, 0.2f, 4, 0.20f, 1.6f, 2, 0 },
        { "Runaway", 1e6, 1e6, 94e3, 270e3, 25e-12, 60e-9, 20e-9, 4, 2, { 1, 1, 0, 1 }, { 1, 1.0f, 0.5f, 0.30f },
          { 40, 60, 40, 30 }, { 8000, 5000, 6000, 5000 }, 0.4f, 3, 0.040f, 1.1f, 7, 2 },
    };
    return m[i < 0 ? 0 : i >= kAmps ? kAmps - 1 : i];
}

#include "gz_amp_levels.h"                  // measured loudness of every amp and cabinet (written by calibrate.cpp)

struct AmpSet
{
    int model = 0;
    float gain = 0.5f, bass = 0.5f, middle = 0.5f, treble = 0.5f, presence = 0.5f, master = 0.5f, sag = 0.5f;   // all 0..1
    float starve = 0, crossover = 0, gate = 0, squeal = 0;                                                        // BENT, 0 = stock
};

class Amp
{
public:
    void prepare(float fs)
    {
        fs_ = fs; fs4_ = 2 * fs;
        envA_ = 1 - std::exp(-1.0f / (0.012f * fs4_)); envR_ = 1 - std::exp(-1.0f / (0.16f * fs4_));
        biasA_ = 1 - std::exp(-1.0f / (0.004f * fs4_)); biasR_ = 1 - std::exp(-1.0f / (0.030f * fs4_));
        reset();
        power_ = curves().pow_[0]; have_ = -1;
    }
    void reset()
    {
        up1_.clear(); dn1_.clear();
        for (auto& s : st_) s.cap = s.lp = s.bias = 0;
        z_[0] = z_[1] = z_[2] = 0; env_ = 0; ot_ = 0; brightLp_ = 0; bump_.clear(); rise_.clear(); dc_ = 0; fb_ = 0; gateEnv_ = 0;
    }
    // call every 16 to 64 samples: everything glides from where it is
    void set(const AmpSet& s)
    {
        const bool jump = have_ < 0;
        const int was = model_;
        model_ = s.model;
        const AmpModel& m = ampModel(model_);
        const float k = jump ? 1.0f : 0.25f;
        auto go = [k](float& v, float to) { v += k * (to - v); };
        go(gain_, s.gain); go(bass_, s.bass); go(mid_, s.middle); go(treb_, s.treble); go(pres_, s.presence); go(mast_, s.master); go(sag_, s.sag);
        starve_ = s.starve; cross_ = s.crossover; gate_ = s.gate; squeal_ = s.squeal;
        pot_ = dbGain(-44.0f + 44.0f * std::pow(gain_, 0.8f)) * (gain_ < 0.004f ? gain_ * 250.0f : 1.0f);
        brightAmt_ = m.bright * (1 - gain_) * 1.6f;
        brightG_ = onePole(1500, fs4_);
        drive_ = m.drive * dbGain(-26.0f + 40.0f * mast_) * (m.stages == 1 ? 3.0f : 1.0f);
        if (jump || was != model_)
        {
            n_ = m.stages; power_ = curves().pow_[m.power];
            for (int i = 0; i < n_; ++i)
            {
                Stage& t = st_[i];
                t.hp = onePole(m.hp[i], fs4_); t.lpg = onePole(m.lp[i], fs4_); t.curve = curves().tri[m.curve[i]];
                t.pot = i == 1 || n_ == 1; t.level = m.level[i] > 0 ? m.level[i] : 1.0f; t.stack = i + 1 == m.stackAfter;
            }
            if (n_ == 1) st_[0].level = 1;
        }
        hold_ = 1.0f / (1.0f + (m.sag * 2.0f * sag_ + starve_ * 1.5f) * env_);   // the supply is slow: once a call is enough
        otHp_ = onePole(45, fs4_);
        bump_.peak(95, 1.1, m.bump + 1.0, fs_);
        rise_.highShelf(2600, m.rise - 5.0 + 10.0 * pres_, fs_);
        const float key = treb_ * 1.01f + bass_ * 37.0f + mid_ * 1511.0f + (float)model_ * 7919.0f;
        if (key != key_ || jump) { key_ = key; stack(m); }
        level_ = makeup(model_, gain_, mast_);
        have_ = 1;
    }
    float run(float in)
    {
        // Twice is enough here: every stage has its own low-pass, and what still folds back lands above the loudspeaker.
        static const HalfBand<8> half(7.0);
        float a, b;
        up1_.run(half, in, a, b);
        const Curves& cv = curves();
        a = valve(a, cv); b = valve(b, cv);
        float y = dn1_.run(half, a, b);
        y = rise_.run(bump_.run(y));
        return y * level_;
    }
    float supply() const { return env_; }                             // how hard the power amp works, for the picture
    static constexpr int kLatency = 15;                                // samples, measured (tests)

private:
    struct Stage { float cap = 0, lp = 0, bias = 0, level = 1, hp = 0, lpg = 0; const float* curve = nullptr; bool pot = false, stack = false; };

    float valve(float in, const Curves& cv)
    {
        float v = in * 0.5f + squeal_ * fb_;                           // full scale = half a volt of guitar
        for (int i = 0; i < n_; ++i)
        {
            Stage& s = st_[i];
            if (s.pot) { brightLp_ += brightG_ * (v - brightLp_); v = (v + brightAmt_ * (v - brightLp_)) * pot_; }
            v *= s.level;
            s.cap += s.hp * (v - s.cap);
            s.lp += s.lpg * (v - s.cap - s.lp); v = s.lp;
            const float to = clampf(v - 0.9f + 0.8f * gate_, 0.0f, 6.0f) * 0.5f, d = to - s.bias;
            s.bias += (d > 0 ? biasA_ : biasR_ * (1 - 0.8f * gate_)) * d;
            v = Curves::read(s.curve, v - s.bias * (1 + 5 * gate_) - starve_ * 1.6f, Curves::kVin);
            if (s.stack) v = tone(v);
        }
        float x = v * drive_;
        if (cross_ > 0) { const float d = cross_ * 0.35f; x = x > d ? x - d : x < -d ? x + d : 0; }
        float y = Curves::read(power_, x, Curves::kPin) * hold_;
        const float d = std::fabs(y) - env_;
        env_ += (d > 0 ? envA_ : envR_) * d;
        ot_ += otHp_ * (y - ot_); y -= ot_;
        fb_ = clampf(y, -1, 1) * 0.02f;
        (void)cv;
        return y;
    }
    float tone(float x)
    {
        const double y = b_[0] * x + z_[0];
        z_[0] = b_[1] * x - a_[1] * y + z_[1];
        z_[1] = b_[2] * x - a_[2] * y + z_[2];
        z_[2] = b_[3] * x - a_[3] * y;
        return (float)y;
    }
    void stack(const AmpModel& M)
    {
        const double t = clampf(treb_, 0.001f, 0.999f), m = clampf(mid_, 0.001f, 0.999f), l = std::exp((clampf(bass_, 0, 1) - 1) * 3.4);
        const double R1 = M.r1, R2 = M.r2, R3 = M.r3, R4 = M.r4, C1 = M.c1, C2 = M.c2, C3 = M.c3;
        const double b1 = t * C1 * R1 + m * C3 * R3 + l * (C1 * R2 + C2 * R2) + (C1 * R3 + C2 * R3);
        const double b2 = t * (C1 * C2 * R1 * R4 + C1 * C3 * R1 * R4) - m * m * (C1 * C3 * R3 * R3 + C2 * C3 * R3 * R3)
                        + m * (C1 * C3 * R1 * R3 + C1 * C3 * R3 * R3 + C2 * C3 * R3 * R3)
                        + l * (C1 * C2 * R1 * R2 + C1 * C2 * R2 * R4 + C1 * C3 * R2 * R4)
                        + l * m * (C1 * C3 * R2 * R3 + C2 * C3 * R2 * R3) + (C1 * C2 * R1 * R3 + C1 * C2 * R3 * R4 + C1 * C3 * R3 * R4);
        const double q = C1 * C2 * C3;
        const double b3 = l * m * q * (R1 * R2 * R3 + R2 * R3 * R4) - m * m * q * (R1 * R3 * R3 + R3 * R3 * R4)
                        + m * q * (R1 * R3 * R3 + R3 * R3 * R4) + t * q * R1 * R3 * R4 - t * m * q * R1 * R3 * R4 + t * l * q * R1 * R2 * R4;
        const double a1 = (C1 * R1 + C1 * R3 + C2 * R3 + C2 * R4 + C3 * R4) + m * C3 * R3 + l * (C1 * R2 + C2 * R2);
        const double a2 = m * (C1 * C3 * R1 * R3 - C2 * C3 * R3 * R4 + C1 * C3 * R3 * R3 + C2 * C3 * R3 * R3)
                        + l * m * (C1 * C3 * R2 * R3 + C2 * C3 * R2 * R3) - m * m * (C1 * C3 * R3 * R3 + C2 * C3 * R3 * R3)
                        + l * (C1 * C2 * R2 * R4 + C1 * C2 * R1 * R2 + C1 * C3 * R2 * R4 + C2 * C3 * R2 * R4)
                        + (C1 * C2 * R1 * R4 + C1 * C3 * R1 * R4 + C1 * C2 * R3 * R4 + C1 * C2 * R1 * R3 + C1 * C3 * R3 * R4 + C2 * C3 * R3 * R4);
        const double a3 = l * m * q * (R1 * R2 * R3 + R2 * R3 * R4) - m * m * q * (R1 * R3 * R3 + R3 * R3 * R4)
                        + m * q * (R3 * R3 * R4 + R1 * R3 * R3 - R1 * R3 * R4) + l * q * R1 * R2 * R4 + q * R1 * R3 * R4;
        const double c = 2.0 * fs4_, c2 = c * c, c3 = c2 * c;          // bilinear transform
        const double A0 = 1 + a1 * c + a2 * c2 + a3 * c3;
        b_[0] = (b1 * c + b2 * c2 + b3 * c3) / A0;
        b_[1] = (b1 * c - b2 * c2 - 3 * b3 * c3) / A0;
        b_[2] = (-b1 * c - b2 * c2 + 3 * b3 * c3) / A0;
        b_[3] = (-b1 * c + b2 * c2 - b3 * c3) / A0;
        a_[1] = (3 + a1 * c - a2 * c2 - 3 * a3 * c3) / A0;
        a_[2] = (3 - a1 * c - a2 * c2 + 3 * a3 * c3) / A0;
        a_[3] = (1 - a1 * c + a2 * c2 - a3 * c3) / A0;
    }

    float fs_ = 44100, fs4_ = 176400;
    int model_ = 0, have_ = -1;
    float gain_ = 0.5f, bass_ = 0.5f, mid_ = 0.5f, treb_ = 0.5f, pres_ = 0.5f, mast_ = 0.5f, sag_ = 0.5f, key_ = -1;
    float starve_ = 0, cross_ = 0, gate_ = 0, squeal_ = 0, fb_ = 0, gateEnv_ = 0;
    float pot_ = 0.1f, brightAmt_ = 0, brightG_ = 0, brightLp_ = 0, drive_ = 0, level_ = 1;
    int n_ = 0;
    const float* power_ = nullptr;
    float hold_ = 1;
    float otHp_ = 0, ot_ = 0, dc_ = 0, env_ = 0, envA_ = 0, envR_ = 0, biasA_ = 0, biasR_ = 0;
    double b_[4] = {}, a_[4] = {}, z_[3] = {};   // double: a third-order filter with poles near zero hertz
    Stage st_[4];
    Biquad bump_, rise_;
    Up2<8> up1_; Down2<8> dn1_;
};

// ---- the cabinets ----------------------------------------------------------------------------------------------------------
enum class Odd { None, Vinyl, Radio, Water, Rotor, Torn, Robot, Horn };
struct Mode { float f, q, db; };
struct CabModel
{
    const char* name;
    float low, lowQ;                        // where the cone and the box stop, and how hard they thump there
    float curve[9][2];                      // Hz, dB
    float ripple; uint32_t seed;            // cone break-up, dB
    float backMs, back;                     // open back: the rear wave arriving late (0 = closed)
    int taps;
    Mode mode[8];
    Odd odd;
};

constexpr int kCabs = 21;
inline const CabModel& cabModel(int i)
{
    static const CabModel c[kCabs] = {
        { "1x8 Practice", 130, 1.3f, {{200,1},{420,0},{900,2},{1800,3},{2900,6},{4200,2},{5600,-8},{8000,-24},{16000,-45}}, 3.5f, 11, 1.1f, -0.35f, 512, {}, Odd::None },
        { "1x12 Tweed", 95, 1.2f, {{200,2},{450,1},{900,0},{1600,1},{2600,5},{3800,3},{5200,-5},{8000,-21},{16000,-44}}, 3, 22, 1.7f, -0.40f, 512, {}, Odd::None },
        { "4x10 Tweed", 88, 1.1f, {{200,2},{420,-1},{850,-1},{1500,2},{2700,6},{4300,5},{6000,-3},{9000,-20},{16000,-42}}, 3.5f, 33, 1.9f, -0.35f, 512, {}, Odd::None },
        { "2x12 Black", 85, 1.0f, {{200,1},{420,-3},{800,-3},{1500,0},{2600,4},{3900,6},{5600,1},{8500,-17},{16000,-40}}, 3, 44, 2.1f, -0.38f, 512, {}, Odd::None },
        { "2x12 Chime", 90, 1.1f, {{200,1},{450,0},{900,1},{1500,2},{2300,7},{3300,4},{4600,6},{7500,-15},{16000,-40}}, 3.5f, 55, 1.8f, -0.42f, 512, {}, Odd::None },
        { "4x12 Green", 92, 1.35f, {{200,3},{400,1},{800,1},{1400,4},{2300,6},{3300,3},{4600,-3},{7000,-22},{16000,-48}}, 3, 66, 0, 0, 512, {}, Odd::None },
        { "4x12 Vintage", 82, 1.3f, {{200,3},{420,-2},{850,0},{1500,3},{2300,7},{3500,6},{4900,-1},{7000,-21},{16000,-48}}, 3, 77, 0, 0, 512, {}, Odd::None },
        { "4x12 Slant", 80, 1.5f, {{200,4},{420,-3},{800,-3},{1500,-1},{2600,4},{4000,6},{5600,1},{8000,-18},{16000,-45}}, 2.5f, 88, 0, 0, 512, {}, Odd::None },
        { "2x12 Jazz", 75, 0.9f, {{200,0},{420,-2},{900,-1},{1800,2},{3000,4},{4500,5},{6500,2},{9500,-12},{16000,-34}}, 2, 99, 1.6f, -0.30f, 512, {}, Odd::None },
        { "1x15 Combo", 58, 1.2f, {{200,3},{420,2},{850,1},{1400,3},{2100,4},{3000,0},{4200,-8},{6500,-25},{16000,-50}}, 3, 111, 2.4f, -0.36f, 512, {}, Odd::None },
        { "Record Crate", 120, 1.8f, {{200,3},{420,4},{800,1},{1500,2},{2600,4},{4000,1},{5500,-5},{8000,-18},{16000,-40}}, 5, 123, 0.9f, 0.45f, 768,
          {{172,16,7},{264,20,5},{391,24,4},{655,26,2}}, Odd::Vinyl },
        { "Oil Drum", 70, 1.2f, {{200,2},{420,1},{800,0},{1600,2},{3000,1},{4500,-2},{6500,-8},{9000,-18},{16000,-38}}, 7, 134, 2.6f, 0.55f, 1024,
          {{86,22,9},{141,34,9},{197,40,12},{344,46,9},{396,60,8},{586,70,6},{911,80,4},{1377,90,3}}, Odd::None },
        { "Gramophone", 230, 2.0f, {{260,0},{420,6},{700,2},{1050,8},{1700,3},{2500,7},{3600,-4},{5000,-20},{16000,-55}}, 6, 145, 1.3f, 0.50f, 768,
          {{318,9,5},{560,11,5},{845,12,4},{1190,14,4},{1620,15,3}}, Odd::Horn },
        { "Pocket Radio", 330, 1.7f, {{340,-2},{600,2},{1000,4},{1700,3},{2700,8},{3800,4},{5200,-6},{7000,-20},{16000,-50}}, 7, 156, 0.4f, 0.40f, 512,
          {{980,10,5},{2140,14,4}}, Odd::Radio },
        { "Telephone", 420, 1.5f, {{420,-1},{700,2},{1100,5},{1700,3},{2300,8},{3000,5},{3500,-8},{4300,-34},{16000,-70}}, 5, 167, 0.3f, 0.35f, 512,
          {{1130,12,5},{2380,16,5}}, Odd::Radio },
        { "Fish Tank", 100, 2.2f, {{200,5},{350,3},{600,-2},{950,-7},{1500,-13},{2400,-20},{4000,-30},{7000,-44},{16000,-65}}, 5, 178, 3.4f, 0.60f, 1024,
          {{212,26,7},{331,32,6},{468,36,5},{702,42,5},{1018,46,4}}, Odd::Water },
        { "Rotor", 75, 1.0f, {{200,2},{420,0},{800,2},{1400,4},{2200,5},{3200,3},{4600,-4},{7000,-17},{16000,-42}}, 4, 189, 0, 0, 512, {}, Odd::Rotor },
        { "Torn Cone", 110, 1.4f, {{200,1},{450,0},{900,3},{1700,5},{2700,7},{3900,4},{5400,-2},{8000,-16},{16000,-40}}, 8, 190, 1.4f, -0.40f, 512,
          {{243,8,4}}, Odd::Torn },
        { "Glass Jug", 140, 2.4f, {{200,2},{420,-3},{800,-3},{1500,1},{2600,4},{4000,6},{6500,3},{9000,-8},{16000,-28}}, 6, 201, 1.0f, 0.50f, 1024,
          {{163,48,11},{612,60,8},{1244,80,8},{1873,95,7},{2590,110,7},{3411,120,5}}, Odd::None },
        { "Toy Robot", 260, 1.6f, {{280,0},{500,3},{900,1},{1500,6},{2400,4},{3500,7},{5000,0},{7500,-14},{16000,-40}}, 7, 212, 0.6f, 0.45f, 512,
          {{524,18,6},{1310,26,6},{2790,34,5}}, Odd::Robot },
        { "Direct", 20, 0.707f, {{200,0},{420,0},{800,0},{1500,0},{2600,0},{4000,0},{6500,0},{9000,0},{16000,0}}, 0, 1, 0, 0, 512, {}, Odd::None },
    };
    return c[i < 0 ? 0 : i >= kCabs ? kCabs - 1 : i];
}

struct CabBank
{
    Impulse ir[kCabs];
    explicit CabBank(double fs)
    {
        constexpr int half = 2048;
        for (int c = 0; c < kCabs; ++c)
        {
            const CabModel& m = cabModel(c);
            ir[c].taps = m.taps;
            for (int side = 0; side < 2; ++side)
            {
                // two microphones: most of the break-up is shared, some of it depends on where you stand
                Rng both{ m.seed * 2654435761u + 7 }, own{ m.seed * 40503u + 977u * (uint32_t)(side + 1) };
                float pf[22], pq[22], pa[22];
                for (int k = 0; k < 22; ++k)
                {
                    const float a = both.bi(), o = own.bi(), f = both.uni(), q = both.uni();
                    pf[k] = 420.0f * std::pow(18.0f, f) * (1 + 0.03f * own.bi());
                    pq[k] = 4 + 10 * q;
                    pa[k] = m.ripple * (0.75f * a + 0.55f * o);
                }
                std::vector<double> db((size_t)half + 1);
                for (int i = 0; i <= half; ++i)
                {
                    const float f = std::max(20.0f, (float)(i * fs / (2.0 * half)));
                    float v = m.curve[0][1];
                    if (f >= m.curve[8][0]) v = m.curve[8][1];
                    else for (int k = 0; k < 8; ++k)
                        if (f >= m.curve[k][0] && f < m.curve[k + 1][0])
                        {
                            float t = std::log(f / m.curve[k][0]) / std::log(m.curve[k + 1][0] / m.curve[k][0]);
                            t = t * t * (3 - 2 * t) * 0.5f + t * 0.5f;
                            v = mix(m.curve[k][1], m.curve[k + 1][1], t);
                        }
                    for (int k = 0; k < 22; ++k)
                    {
                        const float d = pq[k] * (f / pf[k] - pf[k] / f);
                        v += pa[k] / (1 + d * d);
                    }
                    db[(size_t)i] = v;
                }
                const std::vector<double> h = minimumPhase(db);
                std::vector<double> y((size_t)m.taps);
                const int late = (int)(m.backMs * 0.001 * fs * (side ? 1.09 : 1.0));
                for (int n = 0; n < m.taps; ++n)
                {
                    double v = h[(size_t)n];
                    if (m.back != 0 && n >= late) v += m.back * h[(size_t)(n - late)];
                    if (m.back > 0 && n >= 2 * late) v += 0.5 * m.back * m.back * h[(size_t)(n - 2 * late)];
                    const double tail = (double)(n - m.taps * 5 / 8) / (m.taps * 3 / 8);
                    y[(size_t)n] = tail > 0 ? v * (0.5 + 0.5 * std::cos(3.14159265 * tail)) : v;
                }
                float* out = side ? ir[c].r : ir[c].l;
                for (int n = 0; n < m.taps; ++n) out[m.taps - 1 - n] = (float)y[(size_t)n];
            }
        }
    }
};
// One bank a sample rate, shared by every instance, never freed. Call it from the constructor or prepare(), never from process().
inline const CabBank* cabBank(double fs)
{
    curves(); cabLevel(0);                                             // and with it the other tables made on first use
    static std::mutex lock;
    static std::vector<std::pair<int, std::unique_ptr<CabBank>>> banks;
    std::lock_guard<std::mutex> g(lock);
    const int key = (int)(fs + 0.5);
    for (auto& b : banks) if (b.first == key) return b.second.get();
    banks.emplace_back(key, std::unique_ptr<CabBank>(new CabBank(fs)));
    return banks.back().second.get();
}

struct CabSet
{
    int amp = -1;                 // which amp drives it (-1: none); only for evening out the loudness
    int cab = 5;
    float mic = 0.35f;            // 0 = on the dust cap (bright) .. 1 = at the edge (dark)
    float air = 0.1f;             // the room between the cabinet and the microphone
    float thump = 0.5f;           // how hard the box pushes at its low resonance
    float wild = 0.5f;            // the odd cabinets: how much of what makes them odd
};

class Cab
{
public:
    void prepare(float fs, const CabBank* bank)
    {
        fs_ = fs; bank_ = bank; rng_ = Rng{};
        reset();
    }
    void reset()
    {
        for (auto& h : hist_) h.clear();
        std::memset(dl_, 0, sizeof dl_); std::memset(dr_, 0, sizeof dr_); std::memset(room_, 0, sizeof room_);
        for (auto& b : low_) b.clear();
        for (auto& b : res_) b.clear();
        for (auto& b : tilt_) b.clear();
        for (auto& m : mode_) m.clear();
        for (auto& f : formant_) f.clear();
        cab_ = -1; fade_ = 0; env_ = 0; w_ = 0; bub_ = 0; crackle_ = 0; roomL_ = roomR_ = wob_ = 0;
    }
    void set(const CabSet& s)
    {
        want_ = s.cab;
        if (cab_ < 0) { cab_ = want_; fade_ = 1; fresh_ = true; }
        s_ = s;
        if (fresh_ || std::fabs(s.mic - mic_) > 0.002f || std::fabs(s.thump - thump_) > 0.002f)
        {
            mic_ = s.mic; thump_ = s.thump;
            const CabModel& m = cabModel(cab_);
            const bool direct = cab_ == kCabs - 1;
            for (int i = 0; i < 2; ++i)
            {
                low_[i].hp(m.low, direct ? 0.707 : m.lowQ * (0.55 + 0.9 * thump_), fs_);
                res_[i].peak(m.low * 1.5, 0.9, direct ? 0 : -3.0 + 6.0 * thump_, fs_);
                tilt_[i].highShelf(2300, direct ? 0 : 3.0 - 15.0 * mic_, fs_);
            }
            if (fresh_)
                for (int k = 0; k < 8; ++k)
                {
                    const Mode& q = m.mode[k];
                    if (q.f > 0) mode_[k].mode(q.f, q.q, dbGain(q.db - 2.0f) * std::sin(6.2831853f * q.f / fs_), fs_); else mode_[k] = Biquad{};
                    if (q.f <= 0) mode_[k].b0 = 0;
                }
            fresh_ = false;
        }
        lvl_ = cabLevel(cab_) * pairTrim(s_.amp, cab_);
        rate_ = (cabModel(cab_).odd == Odd::Rotor ? 0.55f * std::pow(13.0f, s_.wild) : 0.6f) / fs_;
    }
    // l and r are the two loudspeaker feeds (the same signal for a mono amp); the answers are the two microphones
    void run(float& l, float& r, bool stereo)
    {
        if (want_ != cab_)                                             // change over in a short dip, so nothing clicks
        {
            fade_ -= 1.0f / (0.006f * fs_);
            if (fade_ <= 0)
            {
                cab_ = want_; fade_ = 0; fresh_ = true;
                for (auto& m : mode_) m.clear();
                set(s_);
            }
        }
        else if (fade_ < 1) fade_ = std::min(1.0f, fade_ + 1.0f / (0.012f * fs_));
        const CabModel& m = cabModel(cab_);
        const float in = 0.5f * (l + r);
        env_ += (std::fabs(in) > env_ ? 0.02f : 0.00025f) * (std::fabs(in) - env_);
        if (m.odd == Odd::Torn) { l = torn(l); r = stereo ? torn(r) : l; }
        else if (m.odd == Odd::Radio || m.odd == Odd::Horn)
        {
            const float g = 1 + 5 * s_.wild;
            auto squash = [g](float x) { x *= g; return x / (1 + std::fabs(x)) * (1.25f / (0.5f + 0.5f * g)) * 1.4f; };
            l = squash(l + env_ * 0.06f * s_.wild * rng_.bi()); r = stereo ? squash(r) : l;
        }
        float a = res_[0].run(low_[0].run(l)), b = stereo ? res_[1].run(low_[1].run(r)) : a;
        const Impulse& h = bank_->ir[cab_];
        hist_[0].push(a);
        if (stereo) { hist_[1].push(b); l = hist_[0].mono(h, false); r = hist_[1].mono(h, true); }
        else hist_[0].stereo(h, l, r);
        if (m.mode[0].f > 0)
        {
            const float x = 0.5f * (a + b);
            float even = 0, odd = 0;
            for (int k = 0; k < 8 && m.mode[k].f > 0; ++k) (k & 1 ? odd : even) += mode_[k].run(x);
            const float g = m.odd == Odd::None ? 2 * s_.wild : 1.0f;   // for the boxes that only ring, Wild is the ringing
            l += g * 0.85f * (even + 0.86f * odd); r += g * 0.85f * (0.86f * even + odd);
        }
        l = tilt_[0].run(l); r = tilt_[1].run(r);
        move(m.odd, l, r);
        l *= lvl_ * fade_; r *= lvl_ * fade_;
        // air: a handful of early reflections, darker than the source
        if (s_.air > 0.001f)
        {
            const float g = s_.air * 0.62f;
            auto tap = [this](const float* d, float ms) { return d[(w2_ - (int)(ms * 0.001f * fs_)) & (kRoom - 1)]; };
            const float x = 0.5f * (l + r);
            const float eL = 0.7f * tap(room_, 7.3f) - 0.55f * tap(room_, 13.9f) + 0.45f * tap(room_, 23.1f) + 0.35f * tap(room_, 37.7f);
            const float eR = 0.65f * tap(room_, 9.1f) + 0.55f * tap(room_, 16.7f) - 0.45f * tap(room_, 27.3f) + 0.33f * tap(room_, 41.9f);
            roomL_ += 0.35f * (eL - roomL_); roomR_ += 0.35f * (eR - roomR_);
            w2_ = (w2_ + 1) & (kRoom - 1);
            room_[w2_] = x + 0.2f * (roomL_ - roomR_);          // keep under 0.32: the loop howls at G4
            l += g * roomL_; r += g * roomR_;
        }
    }
    void flush() { for (auto& b : low_) b.flush(); for (auto& b : res_) b.flush(); for (auto& b : tilt_) b.flush(); for (auto& m : mode_) m.flush(); }

private:
    float torn(float x)                                                // a slashed cone: one side flaps, the paper buzzes
    {
        const float w = s_.wild;
        const float y = x > 0 ? x : x * (1 - w) + w * (-0.18f * (-x * 9 / (1 + -x * 9)));
        wob_ += 0.2f * (rng_.bi() - wob_);
        return y + w * 2.2f * std::fabs(x) * wob_;
    }
    float tap(const float* d, float smp) const
    {
        const float p = clampf(smp, 1, kDelay - 4);
        const int i = (int)p; const float f = p - (float)i;
        const float a = d[(w_ - i) & (kDelay - 1)], b = d[(w_ - i - 1) & (kDelay - 1)];
        return a + f * (b - a);
    }
    void move(Odd o, float& l, float& r)
    {
        if (o == Odd::None || o == Odd::Torn || o == Odd::Radio) return;
        ph_ += rate_; if (ph_ >= 1) ph_ -= 1;
        w_ = (w_ + 1) & (kDelay - 1);
        dl_[w_] = l; dr_[w_] = r;
        const float t = ph_ < 0.5f ? 4 * ph_ - 1 : 3 - 4 * ph_;       // a rounded triangle: near enough a sine, no calls
        const float s = t * (1.5f - 0.5f * t * t);
        const float ms = 0.001f * fs_;
        if (o == Odd::Rotor)
        {
            const float ph2 = ph_ + 0.25f - (ph_ >= 0.75f ? 1 : 0), t2 = ph2 < 0.5f ? 4 * ph2 - 1 : 3 - 4 * ph2;
            const float c = t2 * (1.5f - 0.5f * t2 * t2);
            const float x = tap(dl_, ms * (0.9f + 0.33f * s)), y = tap(dr_, ms * (0.9f - 0.33f * s));
            l = x * (1 + 0.42f * c) + 0.35f * y * (1 - 0.42f * c); r = y * (1 - 0.42f * c) + 0.35f * x * (1 + 0.42f * c);
            l *= 0.76f; r *= 0.76f;
        }
        else if (o == Odd::Vinyl || o == Odd::Horn)
        {
            const float w = s_.wild * (o == Odd::Vinyl ? 1.5f : 0.8f);
            const float d = ms * (3 + w * s);
            l = tap(dl_, d); r = tap(dr_, d);
            if (rng_.uni() < 14.0f * s_.wild / fs_) crackle_ = (0.15f + 0.5f * rng_.uni()) * (rng_.next() & 1 ? 1.0f : -1.0f);
            const float c = crackle_ * std::min(env_ * 1.6f, 0.4f) * s_.wild;
            crackle_ *= 0.55f;
            l += c; r += c * 0.8f;
        }
        else if (o == Odd::Water)
        {
            const float w = s_.wild;
            l = tap(dl_, ms * (4 + 2.6f * w * s)); r = tap(dr_, ms * (4 - 2.6f * w * s));
            if (bub_ <= 0.0005f && rng_.uni() < 5.0f * w * std::min(1.0f, env_ * 8) / fs_) { bub_ = 0.25f + 0.4f * rng_.uni(); bubInc_ = (260 + 700 * rng_.uni()) / fs_; bubPan_ = rng_.uni(); }
            if (bub_ > 0.0005f)
            {
                bubPh_ += bubInc_; if (bubPh_ >= 1) bubPh_ -= 1;
                bubInc_ *= 1 + 9.0f / fs_; bub_ *= 1 - 24.0f / fs_;
                const float u = bubPh_ < 0.5f ? 4 * bubPh_ - 1 : 3 - 4 * bubPh_, v = u * (1.5f - 0.5f * u * u) * bub_ * std::min(env_, 0.5f) * 0.7f;
                l += v * (1 - bubPan_); r += v * bubPan_;
            }
        }
        else if (o == Odd::Robot)                                       // servos: two throats that jump from vowel to vowel
        {
            if (--hop_ <= 0)
            {
                static const float v1[6] = { 700, 400, 300, 500, 350, 620 }, v2[6] = { 1150, 1900, 2300, 900, 800, 1700 };
                hop_ = (int)(fs_ * (0.05f + 0.16f * rng_.uni()));
                const int k = (int)(rng_.next() % 6);
                formant_[0].bp(v1[k], 5, fs_); formant_[1].bp(v2[k], 7, fs_);
            }
            buzzPh_ += 58.0f / fs_; if (buzzPh_ >= 1) buzzPh_ -= 1;
            const float x = 0.5f * (l + r), gate = 1 - 0.7f * s_.wild * (buzzPh_ < 0.4f ? 0.0f : 1.0f);
            gateSm_ += 0.08f * (gate - gateSm_);
            const float f = (formant_[0].run(x) + formant_[1].run(x)) * 2.4f * gateSm_;
            l = mix(l, f + 0.2f * l, s_.wild); r = mix(r, f + 0.2f * r, s_.wild);
        }
    }

    static constexpr int kDelay = 1024, kRoom = 8192;
    float fs_ = 44100;
    const CabBank* bank_ = nullptr;
    CabSet s_;
    int cab_ = -1, want_ = 0, w_ = 0, w2_ = 0, hop_ = 0;
    bool fresh_ = true;
    float mic_ = -1, thump_ = -1, fade_ = 0, lvl_ = 1, env_ = 0, ph_ = 0, rate_ = 0, wob_ = 0, crackle_ = 0;
    float bub_ = 0, bubPh_ = 0, bubInc_ = 0, bubPan_ = 0, buzzPh_ = 0, gateSm_ = 1, roomL_ = 0, roomR_ = 0;
    FirHistory hist_[2];
    Biquad low_[2], res_[2], tilt_[2], mode_[8], formant_[2];
    float dl_[kDelay] = {}, dr_[kDelay] = {}, room_[kRoom] = {};
    Rng rng_;
};

}  // namespace gz
