"""Ruteador de grilla simple (A*) para placas chicas, con numpy.

Capas de pistas: 0 = F.Cu, 1 = In2.Cu, 2 = B.Cu (In1.Cu queda como plano de masa).
Coordenadas en mm, locales de la placa. Los obstáculos se guardan como 'núcleos' (cobre real de cada red)
y para cada red se inflan por (separación + medio ancho de pista), así la pista nueva respeta la separación.
"""
import heapq, math
import numpy as np

NL = 3


class Router:
    def __init__(self, W, H, step=0.05, clearance=0.2, edge_clear=0.3, hole_clear=0.25):
        self.W, self.H, self.s = W, H, step
        self.nx, self.ny = int(round(W / step)) + 1, int(round(H / step)) + 1
        self.cl, self.ecl, self.hcl = clearance, edge_clear, hole_clear
        self.owner = np.full((NL, self.ny, self.nx), -1, dtype=np.int32)   # -1 libre, >=0 red
        self.inside = np.zeros((self.ny, self.nx), dtype=bool)
        self.hard = np.zeros((self.ny, self.nx), dtype=bool)               # agujeros/zonas prohibidas (todas las capas)
        self.holes = []                                                    # (x, y, r) agujeros sin cobre
        self.pads = np.zeros((self.ny, self.nx), dtype=bool)               # cobre de los pads, de cualquier red
        self.sep_via_pad = 0.2     # del cobre de una vía al de un pad: la vía va al lado, nunca adentro ni pegada
        self._pads_r = {}          # (si no, al soldar, el estaño del pad se escurre por el agujero)
        self.nets = {}
        self.out_segs, self.out_vias = [], []
        # Costo por dirección en cada capa (horizontal, vertical, diagonal) y penalidad por giro:
        # arriba libre; abajo (y la capa interna, si la hay) mejor para recorridos horizontales.
        self.dir_cost = [(1.0, 1.0, 1.15), (1.0, 1.5, 1.3), (1.0, 1.3, 1.2)]
        self.turn_cost = 0.5
        self.h_weight = 1.3

    # ---------- utilidades de grilla ----------
    def ij(self, x, y):
        return int(round(x / self.s)), int(round(y / self.s))

    def xy(self, i, j):
        return round(i * self.s, 4), round(j * self.s, 4)

    def nid(self, net):
        if net not in self.nets:
            self.nets[net] = len(self.nets)
        return self.nets[net]

    def _rect_mask(self, x0, y0, x1, y1):
        i0, j0 = max(0, int(math.floor(x0 / self.s))), max(0, int(math.floor(y0 / self.s)))
        i1, j1 = min(self.nx - 1, int(math.ceil(x1 / self.s))), min(self.ny - 1, int(math.ceil(y1 / self.s)))
        return slice(j0, j1 + 1), slice(i0, i1 + 1)

    def _disk(self, r):
        k = int(math.ceil(r / self.s))
        offs = [(di, dj) for dj in range(-k, k + 1) for di in range(-k, k + 1) if (di * di + dj * dj) * self.s * self.s <= r * r + 1e-9]
        return offs

    def _dilate(self, m, r):
        if r <= 0:
            return m.copy()
        out = np.zeros_like(m)
        for di, dj in self._disk(r):
            src = m[max(0, -dj):self.ny - max(0, dj), max(0, -di):self.nx - max(0, di)]
            out[max(0, dj):self.ny - max(0, -dj), max(0, di):self.nx - max(0, -di)] |= src
        return out

    # ---------- geometría ----------
    def set_board(self, poly):
        """poly: lista de vértices (x, y) del contorno (sin agujeros)."""
        ys, xs = np.mgrid[0:self.ny, 0:self.nx]
        X, Y = xs * self.s, ys * self.s
        inside = np.zeros_like(self.inside)
        n = len(poly)
        for k in range(n):
            (x0, y0), (x1, y1) = poly[k], poly[(k + 1) % n]
            cond = ((y0 > Y) != (y1 > Y))
            with np.errstate(divide="ignore", invalid="ignore"):
                xint = (x1 - x0) * (Y - y0) / (y1 - y0 + 1e-12) + x0
            inside ^= cond & (X < xint)
        self.inside = inside

    def add_keepout_rect(self, x0, y0, x1, y1):
        self.hard[self._rect_mask(x0, y0, x1, y1)] = True

    def layer_off(self, l):
        self.off = getattr(self, "off", set()) | {l}

    def add_hole(self, x, y, r):
        self.holes.append((x, y, r))

    def add_rect(self, net, layers, x0, y0, x1, y1):
        n = self.nid(net) if net else 10_000
        # celdas cuyo centro cae dentro del cobre (sin redondear hacia afuera)
        i0, j0 = max(0, int(math.ceil(x0 / self.s - 1e-9))), max(0, int(math.ceil(y0 / self.s - 1e-9)))
        i1, j1 = min(self.nx - 1, int(math.floor(x1 / self.s + 1e-9))), min(self.ny - 1, int(math.floor(y1 / self.s + 1e-9)))
        sl = (slice(j0, j1 + 1), slice(i0, i1 + 1))
        for l in layers:
            self.owner[l][sl] = n

    def add_seg(self, net, l, x0, y0, x1, y1, w, grow=0.03):
        """Marca el cobre de una pista (o vía) como obstáculo, 'grow' mm más ancho que el real: al pasar a la grilla
        de 0,05 mm, las pistas en diagonal quedaban hasta ~0,01 mm más cerca de lo que pide la regla."""
        n = self.nid(net)
        L = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(L / (self.s * 0.5)))
        r = w / 2 + grow
        for k in range(steps + 1):
            t = k / steps
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            sl = self._rect_mask(x - r, y - r, x + r, y + r)
            # disco aproximado: el rectángulo del radio, recortado por distancia
            jj, ii = np.mgrid[sl]
            d2 = (ii * self.s - x) ** 2 + (jj * self.s - y) ** 2
            sub = self.owner[l][sl]
            sub[d2 <= r * r + 1e-9] = n

    def add_pad(self, x0, y0, x1, y1):
        """Rectángulo de un pad, de la red que sea: las vías se quedan a sep_via_pad de su cobre."""
        self.pads[self._rect_mask(x0, y0, x1, y1)] = True
        self._pads_r = {}

    def _pads_mask(self, r):
        key = round(r, 4)
        if key not in self._pads_r:
            self._pads_r[key] = self._dilate(self.pads, r)
        return self._pads_r[key]

    def apartar(self, via_ok, x, y, r):
        """Saca de via_ok el disco de radio r alrededor de (x, y): ahí no va otra vía (agujero contra agujero)."""
        i0, j0 = self.ij(x, y)
        k = int(r / self.s) + 1
        for dj in range(-k, k + 1):
            for di in range(-k, k + 1):
                if (di * self.s) ** 2 + (dj * self.s) ** 2 <= r * r and 0 <= j0 + dj < self.ny and 0 <= i0 + di < self.nx:
                    via_ok[j0 + dj, i0 + di] = False

    def add_via(self, net, x, y, d):
        for l in range(NL):
            self.add_seg(net, l, x, y, x, y, d)

    # ---------- máscaras para una red ----------
    _static = {}

    def _static_mask(self, r):
        key = round(r, 4)
        if key not in self._static:
            ys, xs = np.mgrid[0:self.ny, 0:self.nx]
            m = self._dilate(~self.inside, self.ecl - self.hcl + r) | self._dilate(self.hard, r - self.hcl)
            # La grilla empieza en el borde de la placa: a la izquierda y arriba no hay celdas "de afuera" que
            # agrandar, así que esa franja se marca aparte (si no, ahí no se respetaba la distancia al borde).
            k = int(math.floor((self.ecl - self.hcl + r) / self.s + 1e-9)) + 1
            m[:k, :] = True
            m[:, :k] = True
            for (hx, hy, hr) in self.holes:
                rr = hr + r
                m |= ((xs * self.s - hx) ** 2 + (ys * self.s - hy) ** 2) <= rr * rr
            self._static[key] = m
        return self._static[key]

    def prepare(self, net, w, via_d=0.6):
        """Máscaras de bloqueo para una red (se calculan una vez por red; las pistas propias no las cambian)."""
        n = self.nid(net)
        foreign = (self.owner != -1) & (self.owner != n)
        r = self.cl + w / 2 + 0.01
        hard = self._static_mask(self.hcl + w / 2 + 0.02)
        blocked = np.zeros_like(foreign)
        for l in range(NL):
            blocked[l] = True if l in getattr(self, 'off', set()) else (self._dilate(foreign[l], r) | hard)
        rv = self.cl + via_d / 2 + 0.02
        via_bad = self._dilate(foreign[[l for l in range(NL) if l not in getattr(self, 'off', set())]].any(axis=0), rv) | self._static_mask(self.hcl + via_d / 2 + 0.02)
        via_bad |= self._pads_mask(via_d / 2 + self.sep_via_pad)      # ni adentro ni pegada a un pad, aunque sea de su red
        return blocked, ~via_bad

    def alcanzable(self, net, desde, w=0.25, anillos=(), gap=0.25):
        """Celdas unidas a 'desde' por cobre de la red: sus pads, sus pistas, sus vías o el relleno de la red.

        Se supone relleno donde entra una pista de ancho w respetando la separación: es más exigente que la regla con
        la que KiCad rellena (0,2 mm de separación y 0,2 mm de ancho mínimo), así que donde acá hay paso, allá hay
        cobre. 'anillos' son los rectángulos de los pads con alivio térmico: el relleno no los toca (queda a 'gap'),
        y sólo cuenta que los una una pista. De capa se cambia en las vías y los pads pasantes de la red.
        desde: lista de (capa, i, j). Devuelve una máscara (NL, ny, nx)."""
        n = self.nid(net)
        blocked, _ = self.prepare(net, w)
        propio = self.owner == n
        anillo = np.zeros((self.ny, self.nx), dtype=bool)
        for (x0, y0, x1, y1) in anillos:
            anillo[self._rect_mask(x0 - gap - self.s, y0 - gap - self.s, x1 + gap + self.s, y1 + gap + self.s)] = True
        paso = (~blocked & ~anillo[None, :, :]) | propio
        for l in getattr(self, "off", set()):
            paso[l] = False
        enlace = propio.all(axis=0)                      # cobre de la red en todas las capas: vía o pad pasante
        # con un borde de celdas sin paso, los vecinos se calculan sumando al índice plano
        ny, nx = self.ny + 2, self.nx + 2
        P = np.zeros((NL, ny, nx), dtype=bool)
        P[:, 1:-1, 1:-1] = paso
        E = np.zeros((ny, nx), dtype=bool)
        E[1:-1, 1:-1] = enlace
        plano, capa = P.reshape(-1), ny * nx
        e_plano = np.tile(E.reshape(-1), NL)
        visto = np.zeros(NL * capa, dtype=bool)
        vecinos = np.array([1, -1, nx, -nx, nx + 1, nx - 1, -nx + 1, -nx - 1])
        f = np.array(sorted({l * capa + (j + 1) * nx + (i + 1) for (l, i, j) in desde
                             if 0 <= i < self.nx and 0 <= j < self.ny}), dtype=np.int64)
        f = f[plano[f]]
        visto[f] = True
        while f.size:
            v = (f[:, None] + vecinos[None, :]).ravel()
            e = f[e_plano[f]]                            # desde una vía, a la misma celda de las otras capas
            if e.size:
                v = np.concatenate([v] + [(e % capa) + l * capa for l in range(NL)])
            v = np.unique(v[plano[v] & ~visto[v]])
            visto[v] = True
            f = v
        return visto.reshape(NL, ny, nx)[:, 1:-1, 1:-1]

    # ---------- búsqueda ----------
    def route(self, net, sources, targets, w=0.25, via_d=0.6, layer_cost=(1.0, 1.15, 1.25), via_cost=14.0,
              allow_layers=(0, 1, 2), max_exp=3_000_000, to_via=False, masks=None, window=None):
        """sources/targets: listas de (l, i, j). Devuelve la lista de celdas del camino o None.
        Si to_via=True, el objetivo es cualquier celda de F.Cu donde quepa una vía (para bajar a un plano)."""
        blocked, via_ok = masks if masks is not None else self.prepare(net, w, via_d)
        blocked = blocked.copy()
        tgt = set(targets)
        for (l, i, j) in tgt:
            blocked[l, j, i] = False
        if tgt:
            ti = [t[1] for t in tgt]; tj = [t[2] for t in tgt]
            bx0, bx1, by0, by1 = min(ti), max(ti), min(tj), max(tj)
        INF = 1e18
        g = np.full((NL, self.ny, self.nx), INF)
        par = {}
        pdir = np.zeros((NL, self.ny, self.nx), dtype=np.int8)
        heap = []
        for (l, i, j) in sources:
            if 0 <= i < self.nx and 0 <= j < self.ny:
                g[l, j, i] = 0
                heapq.heappush(heap, (0.0, 0.0, l, i, j))
        for (l, i, j) in sources:
            if 0 <= i < self.nx and 0 <= j < self.ny:
                blocked[l, j, i] = False
        D8 = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0), (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142)]

        HW = self.h_weight

        def h(i, j):
            if to_via or not tgt:
                return 0.0
            dx = max(bx0 - i, 0, i - bx1); dy = max(by0 - j, 0, j - by1)
            return HW * (max(dx, dy) + 0.4142 * min(dx, dy))

        # Ventana de búsqueda: caja de fuentes y destinos con margen (si falla, se reintenta en toda la placa)
        if window is not None:
            si = [s[1] for s in sources] + [t[1] for t in tgt]
            sj = [s[2] for s in sources] + [t[2] for t in tgt]
            mg = int(window / self.s)
            wx0, wx1 = max(0, min(si) - mg), min(self.nx - 1, max(si) + mg)
            wy0, wy1 = max(0, min(sj) - mg), min(self.ny - 1, max(sj) + mg)
            outside = np.ones((self.ny, self.nx), dtype=bool)
            outside[wy0:wy1 + 1, wx0:wx1 + 1] = False
            blocked |= outside[None, :, :]

        exp = 0
        while heap:
            f, gc, l, i, j = heapq.heappop(heap)
            if gc > g[l, j, i] + 1e-9:
                continue
            exp += 1
            if exp > max_exp:
                return None
            if (l, i, j) in tgt or (to_via and l == 0 and via_ok[j, i] and gc > 0):
                path = [(l, i, j)]
                while (l, i, j) in par:
                    l, i, j = par[(l, i, j)]
                    path.append((l, i, j))
                return path[::-1]
            d0 = pdir[l, j, i]
            dc = self.dir_cost[l]
            for k, (di, dj, c) in enumerate(D8):
                ni, nj = i + di, j + dj
                if not (0 <= ni < self.nx and 0 <= nj < self.ny) or blocked[l, nj, ni]:
                    continue
                turn = 0.0 if (d0 == 0 or d0 == k + 1) else self.turn_cost
                m = dc[0] if dj == 0 else (dc[1] if di == 0 else dc[2])
                ng = gc + c * layer_cost[l] * m + turn
                if ng < g[l, nj, ni] - 1e-9:
                    g[l, nj, ni] = ng
                    par[(l, ni, nj)] = (l, i, j)
                    pdir[l, nj, ni] = k + 1
                    heapq.heappush(heap, (ng + h(ni, nj), ng, l, ni, nj))
            if via_ok[j, i]:
                for nl in allow_layers:
                    if nl == l or blocked[nl, j, i]:
                        continue
                    ng = gc + via_cost
                    if ng < g[nl, j, i] - 1e-9:
                        g[nl, j, i] = ng
                        par[(nl, i, j)] = (l, i, j)
                        pdir[nl, j, i] = 0
                        heapq.heappush(heap, (ng + h(i, j), ng, nl, i, j))
        return None

    def commit(self, net, path, w, via_d):
        """Convierte el camino en segmentos y vías, los registra como obstáculos y los devuelve."""
        segs, vias = [], []
        if not path:
            return segs, vias
        start = path[0]
        prev = path[0]
        pdx = pdy = None
        for cur in path[1:]:
            if cur[0] != prev[0]:
                if prev != start:
                    segs.append((prev[0], start, prev))
                vias.append(self.xy(cur[1], cur[2]))
                start = cur
                pdx = pdy = None
            else:
                dx, dy = cur[1] - prev[1], cur[2] - prev[2]
                if pdx is not None and (dx, dy) != (pdx, pdy):
                    segs.append((prev[0], start, prev))
                    start = prev
                pdx, pdy = dx, dy
            prev = cur
        if prev != start:
            segs.append((prev[0], start, prev))
        out_s = []
        for l, a, b in segs:
            x0, y0 = self.xy(a[1], a[2]); x1, y1 = self.xy(b[1], b[2])
            out_s.append((net, l, x0, y0, x1, y1, w))
            self.add_seg(net, l, x0, y0, x1, y1, w)
        for (x, y) in vias:
            self.add_via(net, x, y, via_d)
        self.out_segs += out_s
        self.out_vias += [(net, x, y, via_d) for (x, y) in vias]
        return out_s, vias
