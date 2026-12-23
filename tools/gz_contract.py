"""gz_contract.py - the ordered parameter list of Acousticz, Electricz and Ampz, and the pages it is laid out on.

Each plugin's tools/panel.py calls these helpers top to bottom; the order of the calls is the order of the parameters,
which is permanent once a version is released (append only). write() makes src/gp_params.h for the C++ and refreshes
plugin.json. Master copy: GreasyCratez-Handbook/shared/guitar/tools (sync.py copies it).
"""
import json

params = []        # (id, name, default, lo, hi, unit, kind, choices, dec, hidden)
pages = {}         # page -> [(caption, [parameter index])]
_refs = []
_cols = _slots = None


def page(name):
    global _cols
    _cols = pages.setdefault(name, [])


def col(caption):
    global _slots
    _slots = []
    _cols.append((caption, _slots))


def ref(id):
    """A parameter that is declared on another page, shown here as well."""
    _refs.append((_slots, len(_slots), id))
    _slots.append(None)


def _put(row, hidden):
    if not hidden:
        _slots.append(len(params))
    params.append(row + (hidden,))


def add(id, name, val, lo=0, hi=100, unit="%", kind="float", dec=0, hidden=False):
    _put((id, name, val, lo, hi, unit, kind, None, dec), hidden)


def whole(id, name, val, lo, hi, unit="", hidden=False):
    _put((id, name, val, lo, hi, unit, "int", None, 0), hidden)


def choice(id, name, opts, index=0, hidden=False):
    _put((id, name, index, 0, len(opts) - 1, "", "choice", list(opts), 0), hidden)


def toggle(id, name, on=0, hidden=True):
    _put((id, name, on, 0, 1, "", "bool", None, 0), hidden)


def finish():
    ids = {p[0]: i for i, p in enumerate(params)}
    assert len(ids) == len(params), "an id is used twice"
    assert len({p[1] for p in params}) == len(params), "a name is used twice: %s" % sorted({p[1] for p in params if [q[1] for q in params].count(p[1]) > 1})
    for slots, at, id in _refs:
        slots[at] = ids[id]
    for name, cols in pages.items():
        for caption, slots in cols:
            assert len(slots) <= 4, (name, caption)
    return ids


def write(root, version, uid, description, sound, extra=""):
    path = root / "plugin.json"
    p = json.loads(path.read_text(encoding="utf-8"))
    p.update(version=version, uid=uid, url="https://greasy.wtf/cratez", description=description)
    path.write_text(json.dumps(p, indent=2) + "\n", encoding="utf-8")
    src = ["// Written by tools/panel.py: do not edit. The order and the ids are permanent once released.", "#pragma once",
           '#include "mpc_plugin.h"', "namespace gp {", "enum Param { " + ", ".join("k" + a[0] for a in params) + ", Count };",
           "constexpr int kSound = %d;                 // parameters from here on only show things" % sound]
    if extra:
        src.append(extra)
    src += ["inline mpc::Param descriptor(int i) {", "    mpc::Param p;", "    switch (i) {"]
    for i, (id, name, v, lo, hi, u, k, c, dec, hidden) in enumerate(params):
        if k == "bool":
            call = 'mpc::boolParam("%s","%s",%s)' % (id, name, "true" if v else "false")
        elif k == "choice":
            call = 'mpc::choiceParam("%s","%s",{%s},%s)' % (id, name, ",".join(json.dumps(t) for t in c), v)
        else:
            call = 'mpc::%sParam("%s","%s",%s,%s,%s,""%s)' % (k, id, name, lo, hi, v, ",%d" % dec if k in ("float", "log") else "")
        src.append("    case %d: p = %s; break;" % (i, call))
    src += ["    default: break;", "    }", "    return p;", "}",
            "constexpr const char* unitOf[] = {" + ",".join('"%s"' % p[5] for p in params) + "};",
            "constexpr bool hiddenAt[] = {" + ",".join("true" if p[9] else "false" for p in params) + "};", "}"]
    (root / "src/gp_params.h").write_text("\n".join(src) + "\n", encoding="utf-8")
    print("panel: %d parameters (%d on knobs), %d pages" % (len(params), sum(not p[9] for p in params), len(pages)))


def write_bank(root, programs, levels, volume_id):
    """src/gp_bank.h from [(name, {id: value})]; levels (name -> dB) overrides the volume."""
    ids = {p[0]: i for i, p in enumerate(params)}
    names = [n for n, _ in programs]
    assert len(set(names)) == len(names), "a program name is used twice"
    most = max(len(v) for _, v in programs) + 1
    out = ["// Written by tools/bank.py: do not edit.", "#pragma once", '#include "gp_params.h"', "namespace gp {",
           "struct BankValue { int id; float value; };", "struct BankProgram { const char* name; int count; BankValue values[%d]; };" % most,
           "static const BankProgram factoryBank[] = {"]
    for name, v in programs:
        v = dict(v)
        if name in levels:
            v[volume_id] = levels[name]
        items = []
        for k, x in v.items():
            _, pname, _, lo, hi, _, kind, opts, _, _ = params[ids[k]]
            if isinstance(x, str):
                assert x in opts, (name, k, x, opts)
                x = opts.index(x)
            x = float(x)
            assert lo <= x <= hi, (name, k, x)
            items.append("{k%s, %gf}" % (k, x) if x != int(x) else "{k%s, %d}" % (k, x))
        assert len(name) <= 24, name
        out.append('    {"%s", %d, {%s}},' % (name, len(v), ", ".join(items)))
    (root / "src/gp_bank.h").write_text("\n".join(out + ["};", "}"]) + "\n", encoding="utf-8")
    print("bank: %d programs%s" % (len(programs), "" if levels else " (not levelled yet)"))
