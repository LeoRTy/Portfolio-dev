"""
Boneco "Contratadas" (mascote V verde) - gerador de pecas coloridas com encaixe por pressao.

Gera:
  saida/boneco_montado.3mf          -> boneco montado, cada cor um objeto (para conferir)
  saida/pecas_<cor>.3mf             -> pecas de cada cor ja deitadas p/ imprimir (mesa 250x250)
  saida/boneco_todas_pecas.3mf      -> todas as pecas em posicao de impressao
  saida/stl/*.stl                   -> STL de cada peca

Unidades em mm. Z para cima, frente do boneco = -Y.
Rodar:  python3 gerar_boneco.py
"""
import os, math, zipfile, struct, json
import numpy as np
from manifold3d import Manifold as M, CrossSection as CS, FillRule, JoinType
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties

# ---------------------------------------------------------------- parametros
CLR = 0.10        # folga radial dos pinos (por lado) -> entra com pressao
CLR_INLAY = 0.06  # folga dos detalhes embutidos (olhos, boca, letras)
SEG = 72          # resolucao das curvas
FONT_BLACK = "/usr/share/fonts/opentype/inter/InterDisplay-Black.otf"
FONT_BLACK_IT = "/usr/share/fonts/opentype/inter/InterDisplay-BlackItalic.otf"
FONT_BOLD = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "saida")

COLORS = {
    "madeira":       ("#8A4B22", "Marrom (madeira)"),
    "dourado":       ("#D8C07A", "Dourado / bege"),
    "preto":         ("#1C1C1C", "Preto"),
    "jeans":         ("#9CBEE0", "Azul claro (jeans)"),
    "branco":        ("#F4F4F2", "Branco"),
    "verde":         ("#6CC04A", "Verde claro"),
    "verde_escuro":  ("#2F6B22", "Verde escuro"),
    "transparente":  ("#DDEEFF", "Transparente (PETG/PLA clear)"),
    "vermelho":      ("#7A1E2B", "Vinho (boca)"),
    "rosa":          ("#E8899A", "Rosa (lingua)"),
}

V = lambda *a: np.array(a, dtype=float)
def unit(v):
    v = np.asarray(v, float); return v / np.linalg.norm(v)

# ---------------------------------------------------------------- primitivas
def frame(p, d, fn=None):
    """matriz 3x4: z local -> d, x local -> fn (lado reto do pino)"""
    d = unit(d)
    if fn is None:
        fn = [1, 0, 0] if abs(d[0]) < 0.9 else [0, 1, 0]
    x = np.asarray(fn, float) - np.dot(fn, d) * d
    x = unit(x); y = np.cross(d, x)
    return np.column_stack([x, y, d, np.asarray(p, float)])

def sph(c, r, seg=SEG): return M.sphere(r, seg).translate(tuple(c))
def ell(c, rad, seg=SEG): return M.sphere(1.0, seg).scale(tuple(rad)).translate(tuple(c))
def hull(*ms): return M.batch_hull(list(ms))
def union(ms):
    ms = [m for m in ms if m is not None]
    return M.batch_boolean(ms, m_op_add()) if len(ms) > 1 else ms[0]
def m_op_add():
    import manifold3d
    return manifold3d.OpType.Add
def cyl_between(p0, p1, r0, r1=None, seg=SEG):
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    L = np.linalg.norm(p1 - p0)
    return M.cylinder(L, r0, r0 if r1 is None else r1, seg).transform(frame(p0, p1 - p0))
def capsule(p0, p1, r0, r1=None):
    return hull(sph(p0, r0), sph(p1, r0 if r1 is None else r1))
def ecyl(cx, cy, rx, ry, z0, z1, seg=SEG):
    return M.cylinder(z1 - z0, 1.0, 1.0, seg).scale((rx, ry, 1.0)).translate((cx, cy, z0))
def keep_below(p, n):
    """mantem {x : (x-p).n <= 0}"""
    return M.cube((900, 900, 450), True).translate((0, 0, -225)).transform(frame(p, n))
def y_le(y0):
    """semi-espaco {y <= y0}"""
    return M.cube((2000, 2000, 2000), True).translate((0, y0 - 1000, 0))
def y_ge(y0):
    return M.cube((2000, 2000, 2000), True).translate((0, y0 + 1000, 0))
def rrect(w, h, r):
    return CS.square((w - 2 * r, h - 2 * r), True).offset(r, JoinType.Round, 2.0, SEG)

# ---------------------------------------------------------------- pinos em D
def d_profile(r, extra=0.0, seg=64):
    c = CS.circle(r + extra, seg)
    f = 0.62 * r + extra
    box = CS.square((4 * r + 4, 4 * r + 4), True).translate((f - 2 * r - 2, 0))
    return c ^ box

def _slab(cs, z):
    return M.extrude(cs, 0.002).translate((0, 0, z - 0.001))

def peg_solid(r, L, back=2.0, ch=0.45):
    p = d_profile(r)
    body = M.extrude(p, L - ch + back + 0.05).translate((0, 0, -back))
    tip = hull(_slab(d_profile(r - 0.02, 0, 50), L - ch), _slab(d_profile(r - ch * 0.8, 0, 50), L))
    return body + tip

def hole_solid(r, L, clr=CLR):
    p = d_profile(r, clr)
    h = M.extrude(p, L + 0.6 + 1.0).translate((0, 0, -1.0))
    cs = 0.35  # chanfro de entrada (ajuda a entrar e compensa pe de elefante)
    mouth = hull(_slab(d_profile(r, clr + cs, 50), -1.0), _slab(d_profile(r, clr + cs, 50), 0.0),
                 _slab(d_profile(r, clr - 0.02, 50), cs + 0.05))
    return h + mouth

# ---------------------------------------------------------------- texto
def text_cs(s, font, height, center, max_w=None, xscale=1.0):
    tp = TextPath((0, 0), s, size=10, prop=FontProperties(fname=font))
    polys = [np.array(p, float) for p in tp.to_polygons() if len(p) >= 3]
    cs = CS(polys, FillRule.EvenOdd)
    b = cs.bounds()
    x0, y0, x1, y1 = b
    k = height / (y1 - y0)
    sx = k * xscale
    if max_w and (x1 - x0) * sx > max_w:
        sx = max_w / (x1 - x0)
    cs = cs.translate((-(x0 + x1) / 2, -(y0 + y1) / 2)).scale((sx, k)).translate(tuple(center))
    return cs

# ---------------------------------------------------------------- embutidos
def surf_y(env, x, z):
    hits = env.ray_cast((x, -600.0, z), (x, 600.0, z))
    return hits[0].position[1] if hits else None

def prism(cs, y_back):
    # cs no plano XZ, extrudado para a frente (-Y) a partir de y_back
    return M.extrude(cs, 600.0).rotate((90, 0, 0)).translate((0, y_back, 0))

def make_inlay(cs, env, depth, front_offset, clr=CLR_INLAY, extra=0.25):
    """peca que encaixa num rebaixo da superficie frontal de env.
    front_offset > 0 -> peca fica saltada; < 0 -> fica rebaixada"""
    pts = []
    for c in (cs, cs.offset(-0.25, JoinType.Round)):
        for poly in c.to_polygons():
            pts.extend(np.asarray(poly).tolist())
    b = cs.bounds()
    pts.append([(b[0] + b[2]) / 2, (b[1] + b[3]) / 2])
    ys = [surf_y(env, x, z) for x, z in pts]
    ys = [y for y in ys if y is not None]
    y_back = max(ys) + depth
    piece = prism(cs, y_back) ^ env.translate((0, -front_offset, 0))
    pocket = prism(cs.offset(clr, JoinType.Round), y_back + extra)
    return piece, pocket

def inlay_per_glyph(cs, env, depth, front_offset, clr=CLR_INLAY):
    pieces, pockets = [], []
    for g in cs.decompose():
        if g.area() < 0.05:
            continue
        p, k = make_inlay(g, env, depth, front_offset, clr)
        pieces.append(p); pockets.append(k)
    return union(pieces), union(pockets)

# ================================================================= GEOMETRIA
def build():
    P = {}      # pecas finais
    meta = {}   # cor + orientacao de impressao
    J = []      # juntas

    # ------------------------------------------------ base de madeira
    base = (M.extrude(rrect(92, 76, 3.0), 11.5).translate((0, 0, -16))
            + hull(M.extrude(rrect(92, 76, 3.0), 0.1).translate((0, 0, -4.6)),
                   M.extrude(rrect(87, 71, 2.5), 0.1).translate((0, 0, -2.6)))
            + M.extrude(rrect(84, 68, 2.0), 2.6).translate((0, 0, -2.6)))
    # ------------------------------------------------ botas
    BX = 9.5
    boots = {}
    for side, sx, ang in (("E", -1, -8.0), ("D", 1, 8.0)):
        sole = hull(ecyl(0, -13.0, 6.6, 6.6, 0, 2.6), ecyl(0, 1.5, 7.4, 7.4, 0, 2.6))
        upper = hull(ell((0, -12.3, 4.7), (6.0, 6.6, 4.5)), ecyl(0, 0, 7.0, 7.0, 2.0, 10.0))
        shaft = ecyl(0, 0, 6.9, 6.9, 2.0, 19.0)
        cuff = ecyl(0, 0, 7.35, 7.35, 16.8, 19.0)
        laces = [capsule((-2.4, -6.75, z), (2.4, -6.75, z), 0.75) for z in (8.5, 11.0, 13.5)]
        laces.append(capsule((-2.2, -9.0, 6.6), (2.2, -9.0, 6.6), 0.75))
        b = union([sole, upper, shaft, cuff] + laces)
        b = b.rotate((0, 0, ang)).translate((sx * BX, 1.0, 0))
        boots[side] = b
    # ------------------------------------------------ calca jeans
    jeans_parts = []
    for sx in (-1, 1):
        jeans_parts.append(capsule((sx * BX, 1.0, 15.0), (sx * 8.2, 0.5, 51.0), 5.9, 6.6))
        jeans_parts.append(ecyl(sx * BX, 1.0, 6.25, 6.25, 15.0, 22.5))
    hips = hull(ell((0, 0.5, 55.0), (14.2, 9.6, 7.5)), sph((-8.2, 0.5, 51.0), 6.6), sph((8.2, 0.5, 51.0), 6.6))
    jeans_raw = union(jeans_parts + [hips])
    # ------------------------------------------------ camiseta
    HEM, COLLAR = 56.0, 97.0
    torso = hull(ecyl(0, 0, 14.6, 10.6, HEM, HEM + 1.5),
                 ecyl(0, 0, 16.4, 11.2, 74.5, 75.5),
                 sph((-13.5, 0, 88.5), 7.2), sph((13.5, 0, 88.5), 7.2),
                 ecyl(0, 0, 8.2, 6.6, COLLAR - 1.0, COLLAR))
    collar = ecyl(0, 0, 6.1, 6.1, COLLAR - 0.5, COLLAR + 0.9) - ecyl(0, 0, 4.62, 4.62, COLLAR - 2, COLLAR + 2)
    # bracos: ombro J -> fim da manga S -> cotovelo E -> punho W
    ARM = {
        "D": dict(J=V(-15, 0, 88), E=V(-32, -2, 75), W=V(-37, -5.5, 86.5), fist_k=5.0),   # levantado (direita do boneco)
        "E": dict(J=V(15, 0, 88), E=V(28, 1, 72), W=V(21, -4, 65), fist_k=4.65),          # mao na cintura
    }
    sleeves = []
    for k, a in ARM.items():
        d = unit(a["E"] - a["J"])
        a["S"] = a["J"] + d * 8.0
        a["d"] = d
        sleeves.append(hull(sph(a["J"], 6.4), cyl_between(a["S"] - d * 0.05, a["S"], 5.5)))
    shirt_raw = union([torso, collar] + sleeves)
    # ------------------------------------------------ cabeca em V + pescoco
    face = ell((0, 0, 121.5), (22.5, 13.5, 19.0))
    prongs = []
    for sx, top_z in ((-1, 157.5), (1, 155.0)):
        b0, t0 = V(sx * 8.0, 0, 118.0), V(sx * 26.5, 0, top_z)
        ax = unit(t0 - b0)
        pr = capsule(b0, t0, 9.6) ^ keep_below(t0 + ax * 7.2, ax)
        prongs.append(pr)
    neck = ecyl(0, 0, 4.5, 4.5, 95.0, 108.0)
    head_raw = union([face] + prongs + [neck])
    # ------------------------------------------------ luvas
    gloves_raw = {}
    for k, a in ARM.items():
        u = unit(a["W"] - a["E"]); a["u"] = u
        F = a["W"] + u * a["fist_k"]; a["F"] = F
        sx = -1 if k == "D" else 1   # lado externo
        fist = ell(F, (5.7, 5.7, 6.1))
        cuff = cyl_between(a["W"] - u * 1.5, a["W"] + u * 2.6, 4.1, 4.75)
        thumb = capsule(F + V(-sx * 2.4, -4.4, 1.2), F + V(sx * 0.6, -5.0, 2.6), 1.9)
        knuck = [sph(F + V(sx * dx, -4.3, dz), 2.1) for dx, dz in ((-2.0, -2.6), (0.4, -2.9), (2.6, -2.4))]
        gloves_raw[k] = union([fist, cuff, thumb] + knuck)
    # ------------------------------------------------ bracos verdes
    arms_raw = {}
    for k, a in ARM.items():
        arms_raw[k] = capsule(a["S"], a["E"], 3.4, 3.15) + capsule(a["E"], a["W"], 3.15, 2.95)

    # ================= resolve sobreposicoes (quem tem prioridade fica com o material)
    P["base"] = base
    P["bota_E"], P["bota_D"] = boots["E"], boots["D"]
    P["camiseta"] = shirt_raw
    P["calca"] = jeans_raw - boots["E"] - boots["D"] - shirt_raw
    P["cabeca"] = head_raw - shirt_raw
    P["luva_D"] = gloves_raw["D"] - shirt_raw
    P["luva_E"] = gloves_raw["E"] - shirt_raw - jeans_raw
    P["braco_D"] = arms_raw["D"] - shirt_raw - gloves_raw["D"]
    P["braco_E"] = arms_raw["E"] - shirt_raw - gloves_raw["E"]

    # ------------------------------------------------ oculos (transparente)
    head_env = P["cabeca"]
    a_in, b_in, cy, t, z0, z1 = 24.0, 17.5, 0.5, 1.6, 115.5, 132.6
    shell = (ecyl(0, cy, a_in + t, b_in + t, z0, z1, 128) - ecyl(0, cy, a_in, b_in, z0 - 1, z1 + 1, 128))
    rim = (ecyl(0, cy, a_in + t + 0.7, b_in + t + 0.7, z1 - 1.6, z1, 128) - ecyl(0, cy, a_in, b_in, z0 - 1, z1 + 1, 128))
    rimb = (ecyl(0, cy, a_in + t + 0.5, b_in + t + 0.5, z0, z0 + 1.2, 128) - ecyl(0, cy, a_in, b_in, z0 - 1, z1 + 1, 128))
    front = y_le(-1.0)
    # contorno de oculos de seguranca: faixa de cima + duas lentes, recorte do nariz
    outline = (CS.square((64, 5.8), True).translate((0, 129.7))
               + CS.circle(1.0, 96).scale((12.8, 8.6)).translate((-9.6, 124.4))
               + CS.circle(1.0, 96).scale((12.8, 8.6)).translate((9.6, 124.4)))
    outline = outline.offset(-1.0, JoinType.Round).offset(1.0, JoinType.Round)
    visor = (shell + rim) ^ front ^ M.extrude(outline, 800).rotate((90, 0, 0)).translate((0, 400, 0))
    gz = 129.6
    tabs, goggle_pins = [], []
    for sx in (-1, 1):
        yy = -1.5
        ae = (a_in + t / 2) * math.sqrt(1 - ((yy - cy) / (b_in + t / 2)) ** 2)
        Eg = V(sx * ae, yy, gz)
        hits = head_env.ray_cast((sx * 80.0, 0.5, gz), (0.0, 0.5, gz))
        xs = hits[0].position[0]
        tabs.append(hull(sph(Eg, 2.0), sph(V(xs + sx * 0.6, 0.5, gz), 2.0)))
        goggle_pins.append((V(xs, 0.5, gz), V(-sx, 0, 0)))
    P["oculos"] = union([visor] + tabs) - head_raw

    # ------------------------------------------------ protetor auricular (cordinha + plugues)
    a = ARM["D"]; F = a["F"]
    y_e = F[1] - 3.4
    hits = P["luva_D"].ray_cast((F[0], y_e, F[2] + 30), (F[0], y_e, F[2] - 40))
    z_b = min(h.position[2] for h in hits)
    B = V(F[0], y_e, z_b - 1.2)
    ep = [sph(B, 1.7)]
    for dx, pz in ((-3.3, 67.5), (3.2, 68.2)):
        Pp = V(F[0] + dx, y_e, pz)
        mid = (B + Pp) / 2 + V(dx * 0.12, 0, 0)
        ep += [capsule(B, mid, 0.85), capsule(mid, Pp, 0.85)]
        ep.append(ecyl(Pp[0], y_e, 0.95, 0.95, pz - 1.6, pz + 0.3))
        for i, rr in enumerate((1.9, 2.25, 2.55)):
            ztop = pz - 1.5 - 2.05 * i
            ep.append(M.cylinder(2.1, 0.9, rr, SEG).translate((Pp[0], y_e, ztop - 2.1)))
    P["protetor"] = union(ep) - gloves_raw["D"] - arms_raw["D"]

    # ================= juntas (pino em D + furo com folga)
    def joint(peg, hole, p, d, r, L, fn=None, back=2.0):
        f = frame(p, d, fn)
        P[peg] = P[peg] + peg_solid(r, L, back).transform(f)
        P[hole] = P[hole] - hole_solid(r, L).transform(f)
        J.append((peg, hole, r, L))

    for k, sx in (("E", -1), ("D", 1)):
        joint("base", f"bota_{k}", V(sx * BX, 1.0, 0.0), V(0, 0, 1), 3.2, 5.0)
        joint(f"bota_{k}", "calca", V(sx * BX, 1.0, 19.0), V(0, 0, 1), 3.0, 7.0)
    joint("calca", "camiseta", V(0, 0.3, HEM), V(0, 0, 1), 4.5, 8.0)
    joint("camiseta", "cabeca", V(0, 0, COLLAR), V(0, 0, 1), 2.6, 6.0)
    for k in ("E", "D"):
        a = ARM[k]
        n = unit(np.cross(a["E"] - a["S"], a["W"] - a["S"]))
        a["n"] = n
        joint(f"braco_{k}", "camiseta", a["S"], -a["d"], 2.0, 5.0, fn=-n, back=2.5)
        joint(f"braco_{k}", f"luva_{k}", a["W"] - a["u"] * 1.5, a["u"], 1.85, 4.5, fn=-n, back=2.5)
    for p, d in goggle_pins:
        joint("oculos", "cabeca", p, d, 1.15, 3.5, fn=V(0, 0, -1), back=1.6)
    Ljp = (z_b - B[2]) + 3.5
    joint("protetor", "luva_D", B, V(0, 0, 1), 1.0, Ljp, fn=V(0, 1, 0), back=0.5)

    # ================= detalhes embutidos
    head_env = P["cabeca"]
    # olhos + pupilas
    for k, sx in (("E", -1), ("D", 1)):
        x, z = sx * 8.6, 125.0
        ys = surf_y(head_env, x, z)
        c = V(x, ys + 1.4, z); R = V(5.4, 3.4, 6.2)
        eye = ell(c, R) ^ y_le(c[1] + 1.6)
        P["cabeca"] = P["cabeca"] - ell(c, R + CLR_INLAY)
        px, pz = x - sx * 0.9, z - 0.4
        yp = surf_y(eye, px, pz)
        pc = V(px, yp + 0.6, pz); PR = V(2.6, 1.3, 2.85)
        pupil = ell(pc, PR) ^ y_le(pc[1] + 0.8)
        eye = eye - ell(pc, PR + CLR_INLAY)
        P[f"olho_{k}"] = eye
        P[f"pupila_{k}"] = pupil
    # sobrancelhas
    for k, sx in (("E", -1), ("D", 1)):
        ts = np.linspace(0, 1, 24)
        xs = sx * (3.6 + 9.6 * ts)
        zc = 134.4 + 2.3 * np.sin(np.pi * ts) - 0.4 * ts
        w = 1.0 + 0.9 * np.sin(np.pi * ts) + 0.25
        up = np.column_stack([xs, zc + w / 2]); lo = np.column_stack([xs, zc - w / 2])[::-1]
        poly = np.vstack([up, lo])
        if sx < 0: poly = poly[::-1]
        cs = CS([poly], FillRule.EvenOdd).offset(0.3, JoinType.Round).offset(-0.3, JoinType.Round)
        piece, pocket = make_inlay(cs, head_env, 1.0, 0.9)
        P["cabeca"] = P["cabeca"] - pocket
        P[f"sobrancelha_{k}"] = piece
    # boca, dentes, lingua
    xs = np.linspace(-9.0, 9.0, 61)
    ztop = 115.6 + 1.4 * (xs / 9.0) ** 2
    zbot = ztop - 7.0 * np.sqrt(np.clip(1 - (xs / 9.0) ** 2, 0, 1))
    mouth_cs = CS([np.vstack([np.column_stack([xs, zbot]), np.column_stack([xs, ztop])[::-1]])], FillRule.EvenOdd)
    mouth, pocket = make_inlay(mouth_cs, head_env, 2.6, -0.9)
    P["cabeca"] = P["cabeca"] - pocket
    xt = np.linspace(-8.2, 8.2, 41)
    zt = 115.6 + 1.4 * (xt / 9.0) ** 2
    teeth_cs = CS([np.vstack([np.column_stack([xt, zt - 1.9]), np.column_stack([xt, zt + 1])[::-1]])], FillRule.EvenOdd) ^ mouth_cs
    tongue_cs = CS.circle(1.0, 64).scale((4.6, 2.5)).translate((0.8, 110.0)) ^ mouth_cs.offset(-0.7, JoinType.Round)
    teeth, pk = make_inlay(teeth_cs, head_env, 1.5, -0.35)
    mouth = mouth - pk
    tongue, pk = make_inlay(tongue_cs, head_env, 1.5, -0.55)
    mouth = mouth - pk
    P["boca"], P["dentes"], P["lingua"] = mouth, teeth, tongue
    # estampa da camiseta
    shirt_env = P["camiseta"]
    txt = (text_cs("Valeo", FONT_BLACK_IT, 3.4, (6.8, 87.0))
           + text_cs("CONTRA", FONT_BLACK, 4.7, (-0.8, 78.2), max_w=23.5, xscale=0.88)
           + text_cs("TADAS", FONT_BLACK, 4.7, (-0.8, 72.4), max_w=21.0, xscale=0.88))
    letters, pockets = inlay_per_glyph(txt, shirt_env, 0.8, 0.4)
    P["camiseta"] = P["camiseta"] - pockets
    P["estampa"] = letters
    # placa dourada com texto em relevo
    plate_cs = rrect(68, 9.6, 1.2).translate((0, -10.3))
    plate, pocket = make_inlay(plate_cs, base, 1.0, 0.6, clr=0.08)
    P["base"] = P["base"] - pocket
    plate_txt = text_cs("Gestão de Contratadas", FONT_BOLD, 4.2, (0, -10.5), max_w=62.0)
    y_front = surf_y(plate, 0, -10.3)
    P["placa"] = plate
    P["placa_texto"] = prism(plate_txt, y_front) ^ y_ge(y_front - 0.6)  # texto 0.6 mm em relevo

    color = {
        "base": "madeira", "placa": "dourado", "placa_texto": "preto",
        "bota_E": "preto", "bota_D": "preto", "calca": "jeans",
        "camiseta": "branco", "estampa": "verde_escuro",
        "cabeca": "verde", "braco_E": "verde", "braco_D": "verde",
        "luva_E": "branco", "luva_D": "branco",
        "olho_E": "branco", "olho_D": "branco", "pupila_E": "verde_escuro", "pupila_D": "verde_escuro",
        "sobrancelha_E": "verde_escuro", "sobrancelha_D": "verde_escuro",
        "boca": "vermelho", "dentes": "branco", "lingua": "rosa",
        "oculos": "transparente", "protetor": "verde",
    }
    # remove lascas de volume zero geradas pelas booleanas
    for n in list(P):
        comps = P[n].decompose()
        if len(comps) > 1:
            P[n] = union([c for c in comps if c.volume() > 0.02])
        P[n] = P[n].simplify(0.001)   # junta vertices a menos de 1 micron
    return P, color, ARM, J

# ================================================================= orientacao p/ impressao
def rot_to_z(a):
    """matriz 3x4 que leva o vetor a para +Z"""
    f = frame((0, 0, 0), a)
    R = f[:, :3].T
    return np.column_stack([R, np.zeros(3)])

def print_pose(name, m, ARM):
    BACK_DOWN = ("placa", "olho", "pupila", "sobrancelha", "boca", "dentes", "lingua", "estampa", "protetor")
    if name.startswith(BACK_DOWN):
        m = m.rotate((-90, 0, 0))            # verso plano para baixo, frente para cima
    elif name.startswith("braco"):
        k = name[-1]
        m = m.transform(rot_to_z(ARM[k]["n"]))
    elif name.startswith("luva"):
        k = name[-1]
        m = m.transform(rot_to_z(ARM[k]["u"]))   # punho (furo) para baixo
    b = m.bounding_box()
    return m.translate((-(b[0] + b[3]) / 2, -(b[1] + b[4]) / 2, -b[2]))

def pack(items, bed=240.0, gap=5.0):
    """prateleiras simples; devolve lista de (nome, manifold transladado)"""
    items = sorted(items, key=lambda it: -(it[1].bounding_box()[4] - it[1].bounding_box()[1]))
    out, x, y, row_h = [], 0.0, 0.0, 0.0
    for name, m in items:
        b = m.bounding_box(); w, h = b[3] - b[0], b[4] - b[1]
        if x + w > bed and x > 0:
            x, y, row_h = 0.0, y + row_h + gap, 0.0
        out.append((name, m.translate((x - b[0] + 5, y - b[1] + 5, 0))))
        x += w + gap; row_h = max(row_h, h)
    return out

# ================================================================= escrita 3MF / STL
def mesh_arrays(m):
    mesh = m.to_mesh()
    v = np.asarray(mesh.vert_properties)[:, :3].astype(float)
    t = np.asarray(mesh.tri_verts).astype(int)
    return v, t

def write_3mf(path, objects, color_of):
    """objects: lista de (nome, manifold). Cores via basematerials."""
    keys = list(COLORS.keys())
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<model unit="millimeter" xml:lang="pt-BR" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">',
             '<metadata name="Title">Boneco Contratadas</metadata>',
             '<metadata name="Application">gerar_boneco.py</metadata>',
             '<resources>', '<basematerials id="1">']
    for k in keys:
        lines.append(f'<base name="{COLORS[k][1]}" displaycolor="{COLORS[k][0]}FF"/>')
    lines.append('</basematerials>')
    ids = []
    for i, (name, m) in enumerate(objects):
        oid = i + 2
        v, t = mesh_arrays(m)
        ck = color_of(name)
        lines.append(f'<object id="{oid}" type="model" name="{name} ({COLORS[ck][1]})" pid="1" pindex="{keys.index(ck)}"><mesh><vertices>')
        lines.append("".join(f'<vertex x="{a:.4f}" y="{b:.4f}" z="{c:.4f}"/>' for a, b, c in v))
        lines.append('</vertices><triangles>')
        lines.append("".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in t))
        lines.append('</triangles></mesh></object>')
        ids.append(oid)
    lines.append('</resources><build>')
    for oid in ids:
        lines.append(f'<item objectid="{oid}"/>')
    lines.append('</build></model>')
    ct = ('<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", "\n".join(lines))

def write_stl(path, m):
    v, t = mesh_arrays(m)
    tri = v[t]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    data = np.zeros(len(t), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    data["n"] = n; data["v"] = tri
    with open(path, "wb") as f:
        f.write(b"boneco".ljust(80, b" ")); f.write(struct.pack("<I", len(t))); f.write(data.tobytes())

# ================================================================= main
if __name__ == "__main__":
    os.makedirs(os.path.join(OUT, "stl"), exist_ok=True)
    P, color, ARM, J = build()
    names = list(P.keys())

    # ---- verificacoes
    report = {"pecas": {}, "sobreposicoes": []}
    for n in names:
        m = P[n]
        assert m.status().name == "NoError", (n, m.status())
        report["pecas"][n] = dict(cor=color[n], volume_mm3=round(m.volume(), 1),
                                  pedacos=len(m.decompose()), triangulos=m.num_tri())
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            ba, bb = P[a].bounding_box(), P[b].bounding_box()
            if any(ba[k] > bb[k + 3] or bb[k] > ba[k + 3] for k in range(3)):
                continue
            vol = (P[a] ^ P[b]).volume()
            if vol > 0.01:
                report["sobreposicoes"].append((a, b, round(vol, 3)))
    print(json.dumps(report, indent=1, ensure_ascii=False))

    cof = lambda n: color[n]
    write_3mf(os.path.join(OUT, "boneco_montado.3mf"), [(n, P[n]) for n in names], cof)
    posed = {n: print_pose(n, P[n], ARM) for n in names if n != "placa_texto"}
    # placa + texto em relevo numa peca so (imprime de face p/ cima e troca o filamento em 1.6 mm)
    posed["placa"] = print_pose("placa", P["placa"] + P["placa_texto"].translate((0, 0.05, 0)), ARM)
    names = [n for n in names if n != "placa_texto"]
    for n in names:
        write_stl(os.path.join(OUT, "stl", f"{n}.stl"), posed[n])
    groups = {}
    for n in names:
        groups.setdefault(color[n], []).append(n)
    for ck, ns in groups.items():
        write_3mf(os.path.join(OUT, f"pecas_{ck}.3mf"), pack([(n, posed[n]) for n in ns]), cof)
    write_3mf(os.path.join(OUT, "boneco_todas_pecas.3mf"), pack([(n, posed[n]) for n in names], bed=240), cof)
    print("ok")
