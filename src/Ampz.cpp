// GreasyCratez Ampz: guitar amplifiers and loudspeaker cabinets for any track. No samples, no captured impulses.
//
// Signal flow:
//   in -> Input -> Gate -> Tight (low cut) and Edge (treble lift) before the amp
//      -> Amp (src/gz_amp.h): tube stages, the real tone stack, power amp and its sagging supply, at twice the sample rate
//         One amp hears left + right; Two amps give each side its own (about twice the work)
//      -> Cabinet A, and Cabinet B when Blend is up: loudspeaker, box and microphone, each with its own Mic Place
//      -> Low Cut, High Cut -> Mix with the untouched input (held back by the amp's own few samples) -> Level -> out
//   Amp Power off: only the cabinets. Cabinets off: only the amp (for a cabinet of your own later on the track).
//   BENT (all eight only with its switch up): Starve, Crossover, Choke, Howl, Hum, Loose Tube, Coupling Cap.
//
// The parameter list lives in tools/panel.py (it writes src/gp_params.h); ids and order are permanent once released.
// Parameter 0 is Level because the MPC nudges parameter 0 on every load. The last one only drives the picture.
//
// SPDX-License-Identifier: MIT
#include "gp_params.h"
#include "gp_bank.h"
#include "gz_dsp.h"
#include "gz_amp.h"
#include "gc_preset_report.h"
#include <atomic>

using namespace gp;

class Ampz : public mpc::Plugin
{
public:
    Ampz() : mpc::Plugin(info())
    {
        std::vector<float> seed((size_t)Count);
        for (int i = 0; i < Count; ++i)
        {
            mpc::Param d = descriptor(i);
            if (i >= kSound) d.automatable = false;
            addParam(d);
            seed[(size_t)i] = d.def;
        }
        for (const auto& b : factoryBank)
        {
            std::vector<float> p = seed;
            for (int j = 0; j < b.count; ++j) p[(size_t)b.values[j].id] = b.values[j].value;
            addProgram(b.name, p);
        }
        bank_ = gz::cabBank(44100);
    }
    void prepare(double rate, int) override
    {
        bank_.store(gz::cabBank(rate));                                // built here, never in process()
        clear_.store(true, std::memory_order_release);
    }
    void reset() override { clear_.store(true, std::memory_order_release); }

    bool formatValue(int i, float v, std::string& out) override
    {
        if (i >= kSound) { out.clear(); return true; }
        if (i == kgate && v < 0.5f) { out = "Off"; return true; }
        if (i == klowcut && v < 20.5f) { out = "Off"; return true; }
        if (i == khighcut)
        {
            if (v > 19900) { out = "Off"; return true; }
            char b[16]; std::snprintf(b, sizeof b, "%.1f kHz", v * 0.001f); out = b; return true;
        }
        if (!*unitOf[i]) return false;
        out = param(i).display(v) + " " + unitOf[i];
        return true;
    }

    void process(mpc::ProcessContext& ctx) override
    {
        if (ctx.numOutputs < 1 || ctx.numFrames < 1) return;
        const float rate = ctx.sampleRate >= 16000 && ctx.sampleRate <= 192000 ? (float)ctx.sampleRate : 44100.0f;
        if (clear_.exchange(false, std::memory_order_acq_rel) || rate != fs_) start(rate);
        read();
        const float* inL = ctx.numInputs > 0 ? ctx.inputs[0] : nullptr;
        const float* inR = ctx.numInputs > 1 ? ctx.inputs[1] : inL;
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : nullptr;
        const float k = 1 - std::exp(-1.0f / (0.008f * fs_));
        for (int i = 0; i < ctx.numFrames; ++i)
        {
            if (tick_-- <= 0) { tick_ = 31; control(); }
            for (int g = 0; g < Glides; ++g) at_[g] += k * (to_[g] - at_[g]);
            float l = inL ? inL[i] : 0, r = inR ? inR[i] : 0;
            if (!(std::fabs(l) < 32)) l = 0;                            // also catches NaN
            if (!(std::fabs(r) < 32)) r = 0;
            dryL_[w_] = l; dryR_[w_] = r;
            const float dl = dryL_[(w_ - gz::Amp::kLatency) & 63], dr = dryR_[(w_ - gz::Amp::kLatency) & 63];
            w_ = (w_ + 1) & 63;
            const float two = at_[Two];
            float a = l, b = r;
            if (at_[Power] > 0.001f)
            {
                const float m = 0.5f * (l + r);
                float x = front(0, gz::mix(m, l, two)), y = 0;
                x += hum_;
                x = amp_[0].run(x) * loose_ * kEven;
                if (two > 0.001f) { y = amp_[1].run(front(1, r) + hum_) * loose_ * kEven; y = gz::mix(x, y, two); }
                else y = x;
                const float on = at_[Power];
                a = gz::mix(dl, x, on); b = gz::mix(dr, y, on);
            }
            else { a = dl; b = dr; }
            const float box = at_[Box];
            if (box > 0.001f)
            {
                const bool stereo = two > 0.001f || at_[Power] < 0.999f;
                float cl = a, cr = b;
                cab_[0].run(cl, cr, stereo);
                const float bl = at_[Blend];
                if (bl > 0.001f)
                {
                    float el = a, er = b;
                    cab_[1].run(el, er, stereo);
                    const float s = at_[Spread] * 4 * bl * (1 - bl);     // cabinet A leans left, B leans right, most at half and half
                    const float al = (1 - bl) * (1 + s), ar = (1 - bl) * (1 - s), bL = bl * (1 - s), bR = bl * (1 + s);
                    cl = cl * al + el * bL; cr = cr * ar + er * bR;
                }
                a = gz::mix(a, cl, box); b = gz::mix(b, cr, box);
            }
            if (howlAmt_ > 0)                                           // the cabinet is heard by the guitar again, a few milliseconds later
            {
                back_[backAt_] = std::max(-1.0f, std::min(1.0f, a + b)) + 0.0001f * rng_.bi();
                howl_ = howlAmt_ * room_.run(back_[(backAt_ - backBy_) & 1023]);
                backAt_ = (backAt_ + 1) & 1023;
            }
            else howl_ = 0;
            if (cutsOn_)
            {
                a = hi_[0].run(low_[0].run(a)); b = hi_[1].run(low_[1].run(b));
            }
            const float wet = at_[Wet], lev = at_[Lev];
            a = soft(gz::mix(dl, a, wet) * lev); b = soft(gz::mix(dr, b, wet) * lev);
            if (outR) { outL[i] = a; outR[i] = b; } else outL[i] = 0.5f * (a + b);
        }
        for (auto& c : cab_) c.flush();
        for (auto& f : low_) f.flush();
        for (auto& f : hi_) f.flush();
        for (auto& f : edge_) f.flush();
        for (auto& f : fat_) f.flush();
        room_.flush();
        picture(ctx.numFrames);
    }

private:
    static constexpr float kEven = 0.74f;                              // measured: as loud as the untouched track (level_check)
    enum Glide { Wet, Lev, Power, Box, Blend, Spread, Two, In, Glides };

    static mpc::PluginInfo info()
    {
        mpc::PluginInfo i;
        i.name = "Ampz"; i.vendor = "GreasyCratez"; i.isInstrument = false;
        i.uniqueId = MPC_FOURCC('A', 'm', 'p', 'z');
        i.version = 1000;                                              // 0.1.0 = X*10000 + Y*1000 + Z*10
        i.numInputs = 2; i.numOutputs = 2; i.tailSamples = 22050;
        return i;
    }
    static float soft(float x)                                         // straight up to 0.75, then bends below 1
    {
        const float a = std::fabs(x);
        if (a <= 0.75f) return x;
        const float y = 0.75f + 0.25f * (1 - 1 / (1 + (a - 0.75f) * 4));
        return x < 0 ? -y : y;
    }
    void start(float rate)
    {
        fs_ = rate;
        for (auto& a : amp_) a.prepare(rate);
        for (auto& c : cab_) c.prepare(rate, bank_.load());
        for (int i = 0; i < 2; ++i) { low_[i].clear(); hi_[i].clear(); edge_[i].clear(); fat_[i].clear(); tight_[i] = thin_[i] = env_[i] = 0; gain_[i] = 1; }
        std::fill(std::begin(dryL_), std::end(dryL_), 0.0f); std::fill(std::begin(dryR_), std::end(dryR_), 0.0f);
        std::fill(std::begin(back_), std::end(back_), 0.0f); room_.clear(); room_.bp(620, 0.6, rate); howl_ = 0; backAt_ = 0;
        w_ = 0; tick_ = 0; hum_ = humPh_ = 0; loose_ = looseTo_ = 1; looseLeft_ = 0; fresh_ = true; lowHz_ = highHz_ = -1; edgeDb_ = -1; blendWas_ = false;
        quiet_ = (int)(2 * rate); look_ = 0; shown_ = -1;
    }
    void read()
    {
        float p[Count];
        for (int i = 0; i < Count; ++i) p[i] = get(i);
        const bool bent = p[kbend] > 0.5f;
        auto pc = [&p](int i) { return p[i] * 0.01f; };
        gz::AmpSet& s = set_;
        s.model = gz::pick(p[kamp], gz::kAmps);
        s.gain = pc(kgain); s.master = pc(kmaster); s.sag = pc(ksag); s.bass = pc(kbass); s.middle = pc(kmiddle); s.treble = pc(ktreble); s.presence = pc(kpresence);
        s.starve = bent ? pc(kstarve) : 0; s.crossover = bent ? pc(kcrossover) : 0; s.gate = bent ? pc(kchoke) : 0; s.squeal = 0; howlAmt_ = bent ? 0.9f * pc(khowl) * pc(khowl) : 0;
        humAmt_ = bent ? pc(khum) * pc(khum) : 0; looseAmt_ = bent ? pc(kloose) : 0; cap_ = bent ? gz::pick(p[kcap], 3) : 1;
        const int with = p[kampon] > 0.5f ? s.model : -1;
        gz::CabSet& a = cset_[0]; gz::CabSet& b = cset_[1];
        a.amp = b.amp = with; a.cab = gz::pick(p[kcab], gz::kCabs); b.cab = gz::pick(p[kcabb], gz::kCabs);
        a.mic = pc(kmic); b.mic = pc(kmicb); a.air = b.air = pc(kair); a.wild = b.wild = pc(kwild); a.thump = b.thump = pc(kthump);
        gate_ = p[kgate] < 0.5f ? 0 : gz::dbGain(-78 + 0.52f * p[kgate]);
        tightHz_ = p[ktight] < 0.5f ? 0 : 60 * std::pow(8.0f, pc(ktight));
        edgeWant_ = 0.18f * p[kedge]; lowWant_ = p[klowcut]; highWant_ = p[khighcut];
        to_[Wet] = pc(kmix); to_[Lev] = gz::dbGain(p[klevel]) ; to_[Power] = p[kampon] > 0.5f; to_[Box] = p[kcabon] > 0.5f; to_[Blend] = pc(kblend);
        to_[Spread] = pc(kspread); to_[Two] = p[kamps] > 0.5f; to_[In] = gz::dbGain(p[kinput]);
        if (fresh_) { for (int g = 0; g < Glides; ++g) at_[g] = to_[g]; fresh_ = false; }
    }
    // every 32 samples: coefficients, the hum and the bad tube
    void control()
    {
        amp_[0].set(set_);
        const bool two = to_[Two] > 0.5f || at_[Two] > 0.001f;
        if (two) amp_[1].set(set_);
        cab_[0].set(cset_[0]);
        const bool blend = to_[Blend] > 0.001f || at_[Blend] > 0.001f;
        if (blend && !blendWas_) cab_[1].reset();
        blendWas_ = blend;
        if (blend) cab_[1].set(cset_[1]);
        if (lowWant_ != lowHz_ || highWant_ != highHz_)
        {
            lowHz_ = lowWant_; highHz_ = highWant_;
            for (int i = 0; i < 2; ++i) { low_[i].hp(lowHz_ < 20.5f ? 4 : lowHz_, 0.707, fs_); hi_[i].lp(std::min(highHz_, 0.45f * fs_), 0.707, fs_); }
        }
        cutsOn_ = lowHz_ > 20.5f || highHz_ < 19900;
        if (edgeWant_ != edgeDb_) { edgeDb_ = edgeWant_; for (auto& f : edge_) f.highShelf(1100, edgeDb_, fs_); }
        if (cap_ != capWas_) { capWas_ = cap_; for (auto& f : fat_) f.lowShelf(170, cap_ == 2 ? 11 : 0, fs_); }
        tightK_ = tightHz_ > 0 ? gz::onePole(tightHz_, fs_) : 0;
        if (looseAmt_ > 0)
        {
            if (--looseLeft_ <= 0)                                     // the tube rocks in its socket
            {
                const bool out = rng_.uni() < 0.25f + 0.5f * looseAmt_ && looseTo_ > 0.9f;
                looseTo_ = out ? 1 - looseAmt_ * (0.35f + 0.65f * rng_.uni()) : 1;
                looseLeft_ = (int)((out ? 0.01f + 0.10f * rng_.uni() : (0.04f + 0.6f * rng_.uni()) * (1.25f - looseAmt_)) * fs_ / 32);
                spit_ = looseAmt_ * 1.2f;
            }
        }
        else { looseTo_ = 1; spit_ = 0; }
        on_ = gz::onePole(180, fs_);
        backBy_ = std::min(1000, (int)(0.0063f * fs_));
    }
    // what stands before the amp: level, the gate, the hum of a bad supply, Tight, Edge, the swapped capacitor
    float front(int c, float x)
    {
        x *= at_[In];
        if (gate_ > 0)
        {
            const float a = std::fabs(x);
            env_[c] += (a > env_[c] ? 0.02f : 0.0006f) * (a - env_[c]);
            const float want = env_[c] > gate_ ? 1.0f : env_[c] < 0.6f * gate_ ? 0.0f : gain_[c] > 0.5f ? 1.0f : 0.0f;
            gain_[c] += (want > gain_[c] ? 0.02f : 0.0012f) * (want - gain_[c]);
            x *= gain_[c];
        }
        if (c == 0)
        {
            hum_ = 0;
            if (humAmt_ > 0)
            {
                humPh_ += 60 / fs_; if (humPh_ >= 1) humPh_ -= 1;
                const float t = humPh_ * 2 - 1, s = 4 * t * (1 - std::fabs(t)), t2 = 2 * std::fabs(t) - 1;      // 60 Hz, and the rectifier's 120
                hum_ = humAmt_ * (0.05f * s + 0.09f * (t2 * t2 - 0.33f));
            }
            loose_ += on_ * (looseTo_ - loose_);
            hum_ += howl_;
            if (spit_ > 0.0005f) { hum_ += spit_ * rng_.bi() * 0.3f; spit_ *= 1 - 60.0f / fs_; }
        }
        if (tightK_ > 0) { tight_[c] += tightK_ * (x - tight_[c]); x -= tight_[c]; }
        if (cap_ == 0) { thin_[c] += 0.095f * (x - thin_[c]); x = (x - thin_[c]) * 1.5f; }
        else if (cap_ == 2) x = fat_[c].run(x);
        if (edgeDb_ > 0.05f) x = edge_[c].run(x);
        return x;
    }
    // the glow of the tubes on the AMP page: one small number, only when it changes, never right after a load
    void picture(int frames)
    {
        if (quiet_ > 0) { quiet_ -= frames; return; }
        if ((look_ -= frames) > 0) return;
        look_ = (int)(fs_ / 20);
        const int v = to_[Power] > 0.5f ? std::min(7, 1 + (int)(amp_[0].supply() * 9)) : 0;
        if (v == shown_) return;
        shown_ = v; set(kglow, (float)v); notifyHostParameterChanged(kglow);
    }

    std::atomic<const gz::CabBank*> bank_{ nullptr };
    std::atomic<bool> clear_{ true };
    float fs_ = 0;
    gz::Amp amp_[2];
    gz::Cab cab_[2];
    gz::AmpSet set_;
    gz::CabSet cset_[2];
    gz::Biquad low_[2], hi_[2], edge_[2], fat_[2], room_;
    gz::Rng rng_;
    float to_[Glides] = {}, at_[Glides] = {}, dryL_[64] = {}, dryR_[64] = {}, back_[1024] = {}, howlAmt_ = 0, howl_ = 0;
    float gate_ = 0, env_[2] = {}, gain_[2] = { 1, 1 }, tight_[2] = {}, thin_[2] = {}, tightHz_ = 0, tightK_ = 0;
    float edgeWant_ = 0, edgeDb_ = -1, lowWant_ = 20, highWant_ = 20000, lowHz_ = -1, highHz_ = -1;
    float humAmt_ = 0, hum_ = 0, humPh_ = 0, looseAmt_ = 0, loose_ = 1, looseTo_ = 1, spit_ = 0, on_ = 0.02f;
    int backAt_ = 0, backBy_ = 270, w_ = 0, tick_ = 0, looseLeft_ = 0, cap_ = 1, capWas_ = 1, quiet_ = 0, look_ = 0, shown_ = -1;
    bool fresh_ = true, cutsOn_ = false, blendWas_ = false;
};
GC_PLUGIN_ENTRY(Ampz)
