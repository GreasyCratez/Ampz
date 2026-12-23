// Written by tools/bank.py: do not edit.
#pragma once
#include "gp_params.h"
namespace gp {
struct BankValue { int id; float value; };
struct BankProgram { const char* name; int count; BankValue values[13]; };
static const BankProgram factoryBank[] = {
    {"Tangerine Stack", 3, {{kamp, 3}, {kgain, 55}, {kcab, 6}}},
    {"Tweed Edge", 5, {{kamp, 0}, {kgain, 52}, {kcab, 1}, {kair, 18}, {klevel, -2.5f}}},
    {"Black Panel Clean", 6, {{kamp, 1}, {kgain, 28}, {kcab, 3}, {kair, 20}, {kamps, 1}, {klevel, 0.4f}}},
    {"Chime Jangle", 5, {{kamp, 2}, {kgain, 48}, {kcab, 4}, {ktreble, 62}, {klevel, -0.5f}}},
    {"Brit Crunch", 5, {{kamp, 4}, {kgain, 48}, {kcab, 6}, {ktight, 12}, {klevel, 1.1f}}},
    {"Modern Wall", 8, {{kamp, 5}, {kgain, 60}, {kcab, 7}, {ktight, 30}, {kgate, 14}, {kbass, 60}, {kmiddle, 36}, {klevel, -2.2f}}},
    {"Jazz Clean Wide", 6, {{kamp, 6}, {kgain, 32}, {kcab, 8}, {kamps, 1}, {kair, 16}, {klevel, 1.5f}}},
    {"Tiny Tube Kitchen", 5, {{kamp, 7}, {kgain, 60}, {kcab, 0}, {kair, 26}, {klevel, 1.1f}}},
    {"Plexi And Green", 5, {{kamp, 3}, {kgain, 62}, {kcab, 5}, {kbass, 56}, {klevel, -1.1f}}},
    {"Two Boxes", 8, {{kamp, 3}, {kgain, 50}, {kcab, 5}, {kcabb, 6}, {kblend, 50}, {kspread, 100}, {kmicb, 20}, {klevel, -0.9f}}},
    {"Electric Piano Combo", 6, {{kamp, 0}, {kgain, 40}, {kcab, 9}, {kamps, 1}, {kair, 24}, {klevel, -2.7f}}},
    {"Organ Rotor Slow", 6, {{kamp, 7}, {kgain, 40}, {kcab, 16}, {kwild, 14}, {kamps, 1}, {klevel, 1.4f}}},
    {"Organ Rotor Fast", 6, {{kamp, 0}, {kgain, 46}, {kcab, 16}, {kwild, 84}, {kamps, 1}, {klevel, -2}}},
    {"Bass Combo", 7, {{kamp, 1}, {kgain, 40}, {kcab, 9}, {kbass, 62}, {kthump, 68}, {kmic, 46}, {klevel, -2.1f}}},
    {"Bass Grit Under", 6, {{kamp, 0}, {kgain, 70}, {kcab, 2}, {kmix, 45}, {kthump, 60}, {klevel, 0.3f}}},
    {"Drum Smash", 7, {{kamp, 7}, {kgain, 62}, {kcab, 1}, {ksag, 90}, {kair, 46}, {kmix, 55}, {klevel, 2.3f}}},
    {"Break In A Drum", 6, {{kamp, 0}, {kgain, 44}, {kcab, 11}, {kwild, 45}, {kmix, 60}, {klevel, 1}}},
    {"Synth Through Chime", 7, {{kamp, 2}, {kgain, 42}, {kcab, 4}, {kamps, 1}, {kair, 22}, {kpresence, 60}, {klevel, -0.2f}}},
    {"Voice On A Horn", 6, {{kamp, 7}, {kgain, 34}, {kcab, 12}, {kwild, 30}, {klowcut, 140}, {klevel, 4.3f}}},
    {"Amp Only", 5, {{kamp, 1}, {kgain, 36}, {kcabon, 0}, {khighcut, 9000}, {klevel, 1.6f}}},
    {"Cabinet Only", 4, {{kampon, 0}, {kcab, 5}, {kamps, 1}, {klevel, -2.1f}}},
    {"Record Crate", 5, {{kamp, 0}, {kgain, 42}, {kcab, 10}, {kwild, 60}, {klevel, -4.3f}}},
    {"Old Record", 6, {{kamp, 7}, {kgain, 36}, {kcab, 12}, {kwild, 78}, {kamps, 1}, {klevel, 4.8f}}},
    {"Pocket Radio", 5, {{kamp, 7}, {kgain, 44}, {kcab, 13}, {kwild, 58}, {klevel, 3.6f}}},
    {"Bad Line", 5, {{kamp, 8}, {kgain, 42}, {kcab, 14}, {kwild, 60}, {klevel, 6.6f}}},
    {"Fish Tank", 6, {{kamp, 1}, {kgain, 28}, {kcab, 15}, {kwild, 70}, {kamps, 1}, {klevel, 0.1f}}},
    {"Slashed Cone", 5, {{kamp, 0}, {kgain, 58}, {kcab, 17}, {kwild, 66}, {klevel, 0}}},
    {"Glass Jug", 5, {{kamp, 2}, {kgain, 38}, {kcab, 18}, {kwild, 58}, {klevel, -3.5f}}},
    {"Toy Robot", 5, {{kamp, 8}, {kgain, 46}, {kcab, 19}, {kwild, 74}, {klevel, 7.5f}}},
    {"Tank Meets Radio", 9, {{kamp, 0}, {kgain, 40}, {kcab, 15}, {kcabb, 13}, {kblend, 45}, {kspread, 100}, {kwild, 60}, {kamps, 1}, {klevel, 0.7f}}},
    {"Runaway", 6, {{kamp, 9}, {kgain, 78}, {kcab, 7}, {ksag, 88}, {kgate, 20}, {klevel, -0.6f}}},
    {"Dying Battery", 5, {{kamp, 8}, {kgain, 60}, {kcab, 0}, {ksag, 90}, {klevel, 4.2f}}},
    {"Cold Tubes", 7, {{kamp, 0}, {kgain, 52}, {kcab, 2}, {kbend, 1}, {kstarve, 58}, {kcrossover, 20}, {klevel, 5.5f}}},
    {"Choking Valve", 7, {{kamp, 3}, {kgain, 66}, {kcab, 5}, {kbend, 1}, {kchoke, 78}, {kcap, 2}, {klevel, 1.9f}}},
    {"Too Close To The Cab", 6, {{kamp, 4}, {kgain, 60}, {kcab, 6}, {kbend, 1}, {khowl, 72}, {klevel, -6.3f}}},
    {"Loose Tube Radio", 8, {{kamp, 7}, {kgain, 48}, {kcab, 13}, {kbend, 1}, {kloose, 62}, {khum, 26}, {kwild, 50}, {klevel, 3}}},
    {"Everything Is Wrong", 13, {{kamp, 9}, {kgain, 66}, {kcab, 17}, {kbend, 1}, {kstarve, 34}, {kcrossover, 30}, {kchoke, 42}, {khowl, 40}, {khum, 22}, {kloose, 36}, {kcap, 0}, {kwild, 60}, {klevel, 2.5f}}},
};
}
