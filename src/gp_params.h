// Written by tools/panel.py: do not edit. The order and the ids are permanent once released.
#pragma once
#include "mpc_plugin.h"
namespace gp {
enum Param { klevel, kamp, kgain, kmaster, ksag, kbass, kmiddle, ktreble, kpresence, kcab, kmic, kair, kwild, kinput, kgate, ktight, kedge, kcabb, kblend, kmicb, kspread, kcabon, kthump, klowcut, khighcut, kampon, kamps, kmix, kstarve, kcrossover, kchoke, khowl, khum, kloose, kcap, kbend, kglow, Count };
constexpr int kSound = 36;                 // parameters from here on only show things
constexpr int kBends = 28;                  // the BENT page starts here
inline mpc::Param descriptor(int i) {
    mpc::Param p;
    switch (i) {
    case 0: p = mpc::floatParam("level","Level",-24,12,0,"",1); break;
    case 1: p = mpc::choiceParam("amp","Amp",{"Tweed","Black Panel","Chime","Plexi","Brit Lead","Modern","Jazz Clean","Tiny Tube","Dying 9 Volt","Runaway"},3); break;
    case 2: p = mpc::floatParam("gain","Gain",0,100,45,"",0); break;
    case 3: p = mpc::floatParam("master","Master",0,100,45,"",0); break;
    case 4: p = mpc::floatParam("sag","Sag",0,100,50,"",0); break;
    case 5: p = mpc::floatParam("bass","Bass",0,100,50,"",0); break;
    case 6: p = mpc::floatParam("middle","Middle",0,100,50,"",0); break;
    case 7: p = mpc::floatParam("treble","Treble",0,100,55,"",0); break;
    case 8: p = mpc::floatParam("presence","Presence",0,100,50,"",0); break;
    case 9: p = mpc::choiceParam("cab","Cabinet",{"1x8 Practice","1x12 Tweed","4x10 Tweed","2x12 Black","2x12 Chime","4x12 Green","4x12 Vintage","4x12 Slant","2x12 Jazz","1x15 Combo","Record Crate","Oil Drum","Gramophone","Pocket Radio","Telephone","Fish Tank","Rotor","Torn Cone","Glass Jug","Toy Robot","Direct"},6); break;
    case 10: p = mpc::floatParam("mic","Mic Place",0,100,35,"",0); break;
    case 11: p = mpc::floatParam("air","Air",0,100,12,"",0); break;
    case 12: p = mpc::floatParam("wild","Wild",0,100,50,"",0); break;
    case 13: p = mpc::floatParam("input","Input",-18,18,0,"",1); break;
    case 14: p = mpc::floatParam("gate","Gate",0,100,0,"",0); break;
    case 15: p = mpc::floatParam("tight","Tight",0,100,0,"",0); break;
    case 16: p = mpc::floatParam("edge","Edge",0,100,0,"",0); break;
    case 17: p = mpc::choiceParam("cabb","Cabinet B",{"1x8 Practice","1x12 Tweed","4x10 Tweed","2x12 Black","2x12 Chime","4x12 Green","4x12 Vintage","4x12 Slant","2x12 Jazz","1x15 Combo","Record Crate","Oil Drum","Gramophone","Pocket Radio","Telephone","Fish Tank","Rotor","Torn Cone","Glass Jug","Toy Robot","Direct"},10); break;
    case 18: p = mpc::floatParam("blend","Blend",0,100,0,"",0); break;
    case 19: p = mpc::floatParam("micb","Mic Place B",0,100,40,"",0); break;
    case 20: p = mpc::floatParam("spread","Spread",0,100,50,"",0); break;
    case 21: p = mpc::choiceParam("cabon","Cabinets",{"Off","On"},1); break;
    case 22: p = mpc::floatParam("thump","Thump",0,100,50,"",0); break;
    case 23: p = mpc::logParam("lowcut","Low Cut",20,500,20,"",0); break;
    case 24: p = mpc::logParam("highcut","High Cut",1000,20000,20000,"",0); break;
    case 25: p = mpc::choiceParam("ampon","Amp Power",{"Off","On"},1); break;
    case 26: p = mpc::choiceParam("amps","Amps",{"One","Two"},0); break;
    case 27: p = mpc::floatParam("mix","Mix",0,100,100,"",0); break;
    case 28: p = mpc::floatParam("starve","Starve",0,100,0,"",0); break;
    case 29: p = mpc::floatParam("crossover","Crossover",0,100,0,"",0); break;
    case 30: p = mpc::floatParam("choke","Choke",0,100,0,"",0); break;
    case 31: p = mpc::floatParam("howl","Howl",0,100,0,"",0); break;
    case 32: p = mpc::floatParam("hum","Hum",0,100,0,"",0); break;
    case 33: p = mpc::floatParam("loose","Loose Tube",0,100,0,"",0); break;
    case 34: p = mpc::choiceParam("cap","Coupling Cap",{"2n2","22n","220n"},1); break;
    case 35: p = mpc::boolParam("bend","Bend",false); break;
    case 36: p = mpc::intParam("glow","Glow",0,7,0,""); break;
    default: break;
    }
    return p;
}
constexpr const char* unitOf[] = {"dB","","%","%","%","%","%","%","%","","%","%","%","dB","%","%","%","","%","%","%","","%","Hz","Hz","","","%","%","%","%","%","%","%","","",""};
constexpr bool hiddenAt[] = {true,false,false,false,false,false,false,false,false,false,false,false,false,false,false,false,false,false,false,false,false,false,false,false,false,false,false,false,true,true,true,true,true,true,true,true,true};
}
