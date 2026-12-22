"""Lector y escritor mínimo de S-expressions de KiCad (símbolos y esquemáticos)."""
import re

_tok = re.compile(r'\s*(?:(\()|(\))|("(?:[^"\\]|\\.)*")|([^\s()"]+))')


class Sym(str):
    """Átomo sin comillas (palabra clave o número)."""


def parse(text):
    pos, stack, cur = 0, [], []
    while True:
        m = _tok.match(text, pos)
        if not m or m.end() == pos:
            break
        pos = m.end()
        lp, rp, st, at = m.groups()
        if lp:
            stack.append(cur)
            cur = []
        elif rp:
            done = cur
            cur = stack.pop()
            cur.append(done)
        elif st is not None:
            cur.append(st[1:-1].replace('\\"', '"').replace("\\\\", "\\"))
        elif at is not None:
            cur.append(Sym(at))
    return cur[0] if len(cur) == 1 else cur


def q(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def dump(node, indent=0):
    if isinstance(node, list):
        if not node:
            return "()"
        inner = []
        simple = all(not isinstance(x, list) for x in node)
        if simple:
            return "(" + " ".join(atom(x) for x in node) + ")"
        head = []
        rest = []
        for i, x in enumerate(node):
            if not isinstance(x, list) and not rest:
                head.append(atom(x))
            else:
                rest.append(x)
        pad = "\t" * (indent + 1)
        out = "(" + " ".join(head)
        for x in rest:
            out += "\n" + pad + (dump(x, indent + 1) if isinstance(x, list) else atom(x))
        out += "\n" + "\t" * indent + ")"
        return out
    return atom(node)


def atom(x):
    if isinstance(x, Sym):
        return str(x)
    if isinstance(x, bool):
        return "yes" if x else "no"
    if isinstance(x, (int, float)):
        return fmt(x)
    return q(x)


def fmt(v):
    if isinstance(v, int):
        return str(v)
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def find(node, key):
    return [x for x in node if isinstance(x, list) and x and x[0] == key]


def first(node, key):
    r = find(node, key)
    return r[0] if r else None


def load_symbol_lib(path):
    tree = parse(open(path, encoding="utf-8").read())
    syms = {}
    for s in find(tree, "symbol"):
        syms[s[1]] = s
    return syms


def flatten(name, syms):
    """Devuelve una copia del símbolo con 'extends' resuelto (KiCad lo exige en lib_symbols del esquemático)."""
    import copy
    s = copy.deepcopy(syms[name])
    ext = first(s, "extends")
    if not ext:
        return s
    base = flatten(ext[1], syms)
    s.remove(ext)
    props = {p[1]: p for p in find(s, "property")}
    out = [Sym("symbol"), name]
    for x in base[2:]:
        if isinstance(x, list) and x and x[0] == "property" and x[1] in props:
            out.append(props.pop(x[1]))
        elif isinstance(x, list) and x and x[0] == "symbol":
            sub = copy.deepcopy(x)
            sub[1] = sub[1].replace(base[1] + "_", name + "_", 1)
            out.append(sub)
        else:
            out.append(copy.deepcopy(x))
    for p in props.values():
        out.append(p)
    return out


def pins_of(sym):
    """Lista de pines (número, nombre, x, y, ángulo, largo, tipo, unidad) de un símbolo ya aplanado."""
    res = []
    for sub in find(sym, "symbol"):
        m = re.match(r".*_(\d+)_(\d+)$", sub[1])
        unit = int(m.group(1)) if m else 0
        for p in find(sub, "pin"):
            at = first(p, "at")
            ln = first(p, "length")
            name = first(p, "name")
            num = first(p, "number")
            res.append(dict(num=num[1], name=name[1], x=float(at[1]), y=float(at[2]), ang=float(at[3]) if len(at) > 3 else 0.0,
                            length=float(ln[1]) if ln else 2.54, etype=str(p[1]), unit=unit))
    return res
