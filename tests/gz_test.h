// Shared by the tests of Acousticz, Electricz and Ampz: the real plugin class, run without a host.
#pragma once
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <initializer_list>
#include <new>
#include <string>
#include <vector>

// Every allocation is counted, so the test can say that process() makes none.
static thread_local long allocations = 0;
void* operator new(std::size_t n) { ++allocations; if (void* p = std::malloc(n ? n : 1)) return p; std::abort(); }
void* operator new[](std::size_t n) { ++allocations; if (void* p = std::malloc(n ? n : 1)) return p; std::abort(); }
void operator delete(void* p) noexcept { std::free(p); }
void operator delete[](void* p) noexcept { std::free(p); }
void operator delete(void* p, std::size_t) noexcept { std::free(p); }
void operator delete[](void* p, std::size_t) noexcept { std::free(p); }

static int failures = 0;
static void check(bool ok, const std::string& what)
{
    if (!ok) ++failures;
    std::printf("%s %s\n", ok ? "ok  " : "FAIL", what.c_str());
}

template <class P> struct Rig
{
    P* p = nullptr;
    double rate = 44100, bpm = 120, ppq = 0, spent = 0, seconds = 0;
    bool playing = false, finite = true;
    float top = 0;
    long inside = 0;                                                   // allocations made by process()
    float L[512], R[512], A[512], B[512];
    std::vector<float> l, r;

    void open(double sr = 44100, int program = 0)
    {
        delete p;
        rate = sr; playing = false; ppq = 0; finite = true; top = 0;
        p = new P(); p->prepare(sr, 512); p->setProgram(program);
    }
    void block(int n, std::initializer_list<mpc::MidiEvent> ev = {}, bool in = false)
    {
        float* out[2] = { L, R };
        const float* input[2] = { A, B };
        mpc::ProcessContext c;
        c.inputs = input; c.numInputs = in ? 2 : 0; c.outputs = out; c.numOutputs = 2; c.numFrames = n;
        c.midi = ev.begin(); c.numMidiEvents = (int)ev.size(); c.sampleRate = rate;
        c.transport.valid = c.transport.tempoValid = true; c.transport.bpm = bpm;
        c.transport.playing = playing; c.transport.ppqValid = playing; c.transport.ppqPos = ppq;
        const long before = allocations;
        const auto t = std::chrono::steady_clock::now();
        p->process(c);
        spent += std::chrono::duration<double>(std::chrono::steady_clock::now() - t).count(); seconds += n / rate;
        inside += allocations - before;
        if (playing) ppq += n * bpm / (60 * rate);
        for (int i = 0; i < n; ++i)
        {
            if (!std::isfinite(L[i]) || !std::isfinite(R[i])) finite = false;
            top = std::max(top, std::max(std::fabs(L[i]), std::fabs(R[i])));
        }
    }
    float run(double s)                                                // seconds of nothing new; returns the peak
    {
        float m = 0;
        l.clear(); r.clear();
        for (int left = (int)(s * rate); left > 0; left -= 128)
        {
            block(128);
            for (int i = 0; i < 128; ++i) { m = std::max(m, std::max(std::fabs(L[i]), std::fabs(R[i]))); l.push_back(L[i]); r.push_back(R[i]); }
        }
        return m;
    }
};
