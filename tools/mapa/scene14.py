# v27 (sobre a v26): ANDAR DE BAIXO reformulado
#  - placas: só ficam as dos banheiros, agora com símbolos (bonequinho / bonequinha), sem texto
#  - plantas: todas removidas
#  - caixas de som: só as do palco (saem as da pista e das mesas)
#  - entrada: parede-vitrine que separa a porta da pista, fonte atrás dela e caminho de pedra destacado do piso
#  - caminho (sem luz): entrada -> corredor da frente -> meio de cada lado -> pista, escadas do palco, camarote e banheiros
#  - bar do início do lado direito removido (e o lounge do lado esquerdo): na frente agora só mesas e cadeiras
#  - mesas e cadeiras novas, bares dos fundos (um de cada lado) refeitos, tudo simétrico e conferido por código
import sys, os, math, random, inspect
import numpy as np
from scene13 import *
import scene13 as S13
import scene10 as _S10, scene11 as _S11, f11 as _F11, scene11b as _B11
import gen
import drinks as DR


# ---------------------------------------------------------------- limpeza global (placas e plantas)
_PALM, _SHRUB = palm, shrub                                    # v48: guarda as plantas reais antes da limpeza
def _nop(*a, **k): pass


_KEEP = ('sign_wm', 'sign_wf', 'sign_wc', 'sign_club')       # club = nome do clube na fachada de fora


def _wrap_pic(orig):
    if getattr(orig, '_v27', False): return orig

    def pic(tex, cx, cy, cz, w, h, face, th=.1):
        if str(tex).startswith('sign_') and tex not in _KEEP: return
        if tex in ('sign_wm', 'sign_wf'): w = h = 1.8        # placas de símbolo são quadradas
        return orig(tex, cx, cy, cz, w, h, face, th)
    pic._v27 = True
    return pic


for _m in (_S10, _F11, _S11, _B11, S13, sys.modules[__name__]):
    for _n in ('palm', 'shrub', 'planter'):
        if hasattr(_m, _n): setattr(_m, _n, _nop)
    if hasattr(_m, 'pic'): _m.pic = _wrap_pic(_m.pic)

Y0 = DK + .04                    # topo do carpete das laterais (móveis ficam em cima dele)
FOOT = []                        # (nome, x0, x1, z0, z1) do lado leste; o oeste é o espelho
NET = []                         # retângulos do caminho (inteiros, simétricos)


def reg(nm, x0, x1, z0, z1): FOOT.append((nm, min(x0, x1), max(x0, x1), min(z0, z1), max(z0, z1)))


def net(x0, x1, z0, z1): NET.append((x0, x1, z0, z1))


def net_sym(x0, x1, z0, z1): net(x0, x1, z0, z1); net(-x1, -x0, z0, z1)


# ---------------------------------------------------------------- cópias editadas de funções antigas
def _derive(fn, new_name, cuts=(), reps=()):
    src = inspect.getsource(fn)
    for c in cuts:
        assert c in src, c[:60]
        src = src.replace(c, '')
    for a, b in reps:
        assert a in src, a[:60]
        src = src.replace(a, b)
    src = src.replace('def %s(' % fn.__name__, 'def %s(' % new_name, 1)
    exec(compile(src, new_name, 'exec'), globals())


# pista de dança sem as caixas de som dos lados
_src = inspect.getsource(_S10.dance2)
_src = _src[:_src.index("    for s in (-1, 1):\n        for (zz, hh) in ((-9.5, 4.8), (11.5, 4.0)):")]
_src = _src.replace('def dance2(', 'def dance3(').replace('verts, idx = B(name)', 'verts, idx = gen.B(name)')
exec(compile(_src, 'dance3', 'exec'), globals())

# corredor atrás do palco sem as faixas de LED no chão (o caminho é de pedra, sem luz)
_derive(_B11.wc_shell, 'wc_shell3', cuts=("    for z, c in ((-38.0, 'cyan'), (-36.5, 'mag')): N(-21.0, 21.0, DK + .04, DK + .08, z - .04, z + .04, c)\n",))

# camarote: sem o "embaixo" antigo (agora o andar de baixo é redesenhado em ground_east)
_derive(S13.gallery_east, 'gallery_east2', cuts=(
    "    box(30.5, 46.5, DK, DK + 6.6, GN0 - .35, GN0 - .05, 'wall_slat', top='rmetal', s=3, sol=False)\n",
    "    shift_new(B.under_east, DZ)\n", "    under_south()\n"))


# ---------------------------------------------------------------- peças novas
def vring(x, y, z, r, tex='neon_cyan', n=28, th=.07):
    """anel vertical (no plano x-y)"""
    for i in range(n):
        a0 = 2 * math.pi * i / n; a1 = 2 * math.pi * (i + 1) / n
        beam((x + r * math.cos(a0), y + r * math.sin(a0), z), (x + r * math.cos(a1), y + r * math.sin(a1), z), th, tex)


_CH = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'chair_bistro.npz'))
CH_SCALE = 1.0                                   # v44: modelo próprio (furn.py), já em metros (assento a 0,46 m)


def chair2(x, z, tx, tz, col='mag', y=DK):
    """cadeira de bistrô: modelo do Tripo (2,2 mil triângulos), virada para (tx, tz)"""
    dx, dz = tx - x, tz - z; L = math.hypot(dx, dz) or 1.0; dx /= L; dz /= L          # frente do modelo = +z
    nm = 'chair_bistro'
    verts, idx = gen.B(nm); base = len(verts)
    gen.GLOW[nm] = .5
    P = _CH['P'] * CH_SCALE; N = _CH['N']; UV = _CH['UV']
    for i in range(len(P)):
        px, py, pz = P[i]; nx, ny, nz = N[i]
        verts.append([x + px * dz + pz * dx, y + py, z - px * dx + pz * dz, nx * dz + nz * dx, ny, -nx * dx + nz * dz, float(UV[i][0]), float(UV[i][1])])
    idx += [base + int(k) for k in _CH['I'].ravel()]


# ---- modelos do Tripo: banco do bar e mesa de bistrô (3 níveis de detalhe cada; lod_dmsh.py cria os @1 e @2)
_D = os.path.dirname(os.path.abspath(__file__))
STOOL_SC = 1.0           # v44: banco próprio (furn.py), assento a 0,825 m
MESA_SC = 1.0            # v44: mesa própria (furn.py), tampo a 0,76 m e 0,80 m de diâmetro
_STOOL = np.load(os.path.join(_D, 'stool_bar.npz')); _MESA = np.load(os.path.join(_D, 'mesa_bistro.npz'))


def _put(nm, M, sc, x, z, y):
    verts, idx = gen.B(nm); base = len(verts); gen.GLOW[nm] = .5
    P = M['P'] * sc; N = M['N']; UV = M['UV']
    for i in range(len(P)):
        verts.append([x + P[i][0], y + P[i][1], z + P[i][2], N[i][0], N[i][1], N[i][2], float(UV[i][0]), float(UV[i][1])])
    idx += [base + int(k) for k in M['I'].ravel()]


def stool_glb(x, z, y=DK, h=.72, col='mag'):
    """banco do bar: modelo do Tripo (substitui o banco de cilindros)"""
    _put('stool_bar', _STOOL, STOOL_SC, x, z, y)


for _m in list(sys.modules.values()):          # todos os módulos de cena chamam stool(): troca em todos
    if getattr(_m, 'stool', None) is _F11.stool: _m.stool = stool_glb


def chair2_old(x, z, tx, tz, col='mag', y=DK):
    """cadeira estofada: pés de aço, assento, encosto com almofada e fio de luz no topo"""
    f = dirf(x, z, tx, tz); back = FACE_BACK[f]
    Bf, L, D = frame(x - .26, x + .26, z - .26, z + .26, back)
    vt = vtex(col); nc = 'neon_' + ('mag' if col == 'mag' else 'cyan'); h = .46
    for (l, d) in ((.05, .05), (.47, .05), (.05, .47), (.47, .47)):
        Bf(l - .022, l + .022, y, y + h - .06, d - .022, d + .022, 'gold', s=1)
    Bf(0, .52, y + h - .06, y + h, 0, .52, 'rmetal', top='rmetal', s=1)
    Bf(.02, .50, y + h, y + h + .07, .06, .50, vt, top=vt, s=1)
    Bf(0, .52, y + h, y + h + .66, 0, .045, 'rmetal', top='gold', s=1)
    Bf(.05, .47, y + h + .14, y + h + .58, .045, .095, vt, s=1)
    Bf(0, .52, y + h + .62, y + h + .67, 0, .07, 'gold', top='gold', s=1)
    Bf(.1, .42, y + h + .675, y + h + .69, .012, .058, nc, s=1)


def mesa(x, z, col='mag', y=DK, r=.62, h=.74, track=True):
    """mesa de bistrô: modelo do Tripo (tampo com fio de luz, coluna e base) e 4 cadeiras"""
    _put('mesa_bistro', _MESA, MESA_SC, x, z, y)
    rr = .40; hh = .77                              # tampo de 0,80 m a 0,76 m do chão
    solid(x - rr, x + rr, y, y + hh, z - rr, z + rr)
    d = .58                                         # centro do assento a 0,58 m do centro da mesa: a frente do assento entra sob o tampo
    for (dx, dz) in ((0, -1), (1, 0), (0, 1), (-1, 0)):
        chair2(x + dx * d, z + dz * d, x, z, col, y)
    if track: reg('mesa', x - 1.0, x + 1.0, z - 1.0, z + 1.0)


def htable(x, z, col, y):
    hightable(x, z, col, y, 1.08, 3)
    reg('mesa alta', x - 1.25, x + 1.25, z - 1.25, z + 1.25)


# ---------------------------------------------------------------- bar (lado leste; o oeste vem do espelho)
BX0, BX1 = 31.6, 48.4            # balcão
BB0, BB1 = 33.2, 46.8            # armário de fundo (garrafas)
ZW = -33.85                      # face da parede de fundo do bar


def _face(front, x0, x1, z0, z1):
    """devolve F(u0,u1,y0,y1,d0,d1,tex,top,s): caixa pelo comprimento (u) e profundidade para fora (d) da face voltada aos clientes"""
    if front == '+z': return (lambda u0, u1, a, b, d0, d1, t, top=None, s=1: fl(x0 + u0, x0 + u1, a, b, z1 + d0, z1 + d1, t, top, s)), x1 - x0
    if front == '+x': return (lambda u0, u1, a, b, d0, d1, t, top=None, s=1: fl(x1 + d0, x1 + d1, a, b, z0 + u0, z0 + u1, t, top, s)), z1 - z0
    return (lambda u0, u1, a, b, d0, d1, t, top=None, s=1: fl(x0 - d1, x0 - d0, a, b, z0 + u0, z0 + u1, t, top, s)), z1 - z0


def counter(x0, x1, z0, z1, col, front, y):
    """balcão: corpo, painéis de aço/vidro com LED embaixo, pilastras, tampo de pedra com borda de aço, apoio de pés"""
    nc = 'neon_' + ('mag' if col == 'mag' else 'cyan'); oc = 'neon_' + ('cyan' if col == 'mag' else 'mag')
    solid(x0, x1, y, y + 1.14, z0, z1)
    fl(x0, x1, y, y + 1.04, z0, z1, 'rfascia', 'rfascia', s=2)
    fl(x0 - .1, x1 + .1, y + 1.04, y + 1.12, z0 - .1, z1 + .1, 'rstage', 'rstage', s=2)
    fl(x0 - .1, x1 + .1, y + 1.12, y + 1.15, z0 - .1, z1 + .1, 'gold', 'gold', s=1)
    F, L = _face(front, x0, x1, z0, z1)
    n = max(1, int(round(L / 1.05))); w = L / n
    for i in range(n):
        a, b = i * w, (i + 1) * w
        F(a + .07, b - .07, y + .16, y + .96, 0, .035, 'wall_mirror' if i % 2 == 0 else 'rmetal', None, 1)
        F(a + .13, b - .13, y + .08, y + .12, 0, .045, nc if i % 2 == 0 else oc)
        F(b - .03, b + .03, y + .04, y + 1.0, 0, .05, 'gold')
    F(0, .06, y + .04, y + 1.0, 0, .05, 'gold')
    F(0, L, y + 1.0, y + 1.04, 0, .06, nc)                         # fio de luz sob o tampo
    F(0, L, y + .16, y + .2, .36, .42, 'gold')                      # apoio de pés
    for i in range(0, n + 1, 2): F(max(0, i * w - .03), min(L, i * w + .03), y, y + .16, .36, .42, 'gold')


def taps(x, z, y, col):
    """torre de chope: base, haste de aço, barra e três manetes acesas"""
    cylv(x, z, y + 1.15, y + 1.2, .11, 'gold', 8, s=1); cylv(x, z, y + 1.2, y + 1.62, .045, 'gold', 8, s=1)
    fl(x - .3, x + .3, y + 1.5, y + 1.56, z - .04, z + .04, 'gold', s=1)
    for k, dx in enumerate((-.22, 0, .22)):
        cylv(x + dx, z, y + 1.28, y + 1.5, .018, 'neon_' + ('cyan' if (k + (col == 'mag')) % 2 else 'mag'), 6, s=1)
    fl(x - .28, x + .28, y + 1.152, y + 1.16, z - .16, z + .16, 'rstage', s=1)


def glass_rack(x0, x1, z, y):
    """suporte de taças pendurado: duas barras de aço com taças penduradas"""
    for dz in (-.13, .13):
        beam((x0, y, z + dz), (x1, y, z + dz), .03, 'gold')
        n = int((x1 - x0) / .32)
        for i in range(n):
            xg = x0 + .2 + i * (x1 - x0 - .4) / max(1, n - 1)
            cylv(xg, z + dz, y - .26, y - .03, .028, 'rpipe', 6, s=1); cylv(xg, z + dz, y - .3, y - .26, .05, 'rpipe', 6, s=1)
    for xx in (x0 + .1, x1 - .1): tube(xx, z, y, CLs, .012, 'rpipe', 4)


def vitrina(x, z, y, col):
    """vitrine de vidro com prateleiras, garrafas acesas e fio de luz"""
    nc = 'neon_' + ('mag' if col == 'mag' else 'cyan')
    H = 4.7
    for (px, pz) in ((x - .6, z - .3), (x + .6, z - .3), (x - .6, z + .3), (x + .6, z + .3)): fl(px - .04, px + .04, y, y + H, pz - .04, pz + .04, 'gold', s=1)
    fl(x - .66, x + .66, y, y + .14, z - .36, z + .36, 'rfascia', 'gold', s=1); fl(x - .66, x + .66, y + H, y + H + .1, z - .36, z + .36, 'rfascia', 'gold', s=1)
    fl(x - .56, x + .56, y + .14, y + H, z - .3, z - .26, 'wall_mirror', s=1)
    gen.quad('+vidro', (x - .6, y + .14, z + .3), (1.2, 0, 0), (0, H - .14, 0), (0, 0, 1), su=2, sv=2, ax=(0, 1), sub=4)
    gen.quad('+vidro', (x - .6, y + .14, z - .3), (0, 0, .6), (0, H - .14, 0), (-1, 0, 0), su=2, sv=2, ax=(2, 1), sub=4)
    gen.quad('+vidro', (x + .6, y + .14, z - .3), (0, 0, .6), (0, H - .14, 0), (1, 0, 0), su=2, sv=2, ax=(2, 1), sub=4)
    for k in range(5):
        yy = y + .9 + k * .78
        fl(x - .55, x + .55, yy, yy + .04, z - .26, z + .28, 'rstage', s=1)
        N(x - .55, x + .55, yy - .025, yy, z + .22, z + .28, 'mag' if col == 'mag' else 'cyan')
        bottles(x - .5, x + .5, yy + .04, z + .05, '+z', k + 1, .12)


def _bw(axis, w, u0, u1, y, seed=0):
    """parede de bebidas do bar: armário baixo de portas, espelho, 4 prateleiras acesas com garrafas, friso e luz.
    axis 'z': parede em z = w, o bar corre em x (profundidade para +z); axis 'x': parede em x = w, o bar corre em z (profundidade para -x)"""
    def F(a, b, y0, y1, d0, d1, t, top=None, s=1):
        if axis == 'z': fl(a, b, y0, y1, w + d0, w + d1, t, top, s)
        else: fl(w - d1, w - d0, y0, y1, a, b, t, top, s)
    def Nn(a, b, y0, y1, d0, d1, c):
        if axis == 'z': N(a, b, y0, y1, w + d0, w + d1, c)
        else: N(w - d1, w - d0, y0, y1, a, b, c)
    nb = max(1, int(round((u1 - u0) / 1.05))); wd = (u1 - u0) / nb
    F(u0, u1, y, y + 1.0, 0, .55, 'rfascia', 'rstage', 2)
    for i in range(nb):
        xa, xb = u0 + i * wd, u0 + (i + 1) * wd; c = 'cyan' if i % 2 == 0 else 'mag'
        F(xa + .06, xb - .06, y + .14, y + .94, .55, .585, 'wall_mirror' if i % 2 == 0 else 'rmetal', None, 1)
        Nn(xa + .1, xb - .1, y + .07, y + .11, .55, .6, c)
        if i % 2 == 0: Nn(xa + .09, xa + .12, y + .16, y + .92, .585, .6, c)
    F(u0 - .05, u1 + .05, y + 1.0, y + 1.07, -.02, .62, 'rstage', 'rstage', 2)
    F(u0 - .05, u1 + .05, y + 1.07, y + 1.1, .56, .62, 'gold', None, 1)
    F(u0 + .15, u1 - .15, y + 1.45, y + 4.4, 0, .04, 'wall_mirror', None, 2)
    for (a, b, c, d) in ((u0 + .1, u1 - .1, y + 1.4, y + 1.46), (u0 + .1, u1 - .1, y + 4.4, y + 4.46)): F(a, b, c, d, 0, .08, 'gold')
    for uu in (u0 + .1, u1 - .16): F(uu, uu + .06, y + 1.4, y + 4.46, 0, .08, 'gold')
    for k, ty in enumerate((1.6, 2.3, 3.0, 3.7)):
        F(u0 + .25, u1 - .25, y + ty, y + ty + .045, .04, .4, 'rstage')
        Nn(u0 + .25, u1 - .25, y + ty - .03, y + ty, .34, .4, 'cyan' if k % 2 == 0 else 'mag')
        DR.shelf_row(axis, w, u0 + .3, u1 - .3, y + ty + .045, .22, seed, k)          # v54: garrafas de verdade, variadas
    F(u0, u1, y + 4.6, y + 4.86, 0, .6, 'rfascia', 'gold', 2)
    Nn(u0, u1, y + 4.54, y + 4.59, .5, .58, 'mag')


def glass_rack_z(z0, z1, x, y):
    """suporte de taças pendurado, na direção de z (para o braço da parede leste)"""
    for dx in (-.13, .13):
        beam((x + dx, y, z0), (x + dx, y, z1), .03, 'gold')
        n = int((z1 - z0) / .32)
        for i in range(n):
            zg = z0 + .2 + i * (z1 - z0 - .4) / max(1, n - 1)
            cylv(x + dx, zg, y - .26, y - .03, .028, 'rpipe', 6, s=1); cylv(x + dx, zg, y - .3, y - .26, .05, 'rpipe', 6, s=1)
    for zz in (z0 + .1, z1 - .1): tube(x, zz, y, CLs, .012, 'rpipe', 4)


# v53: o bar é UM só, em L, sem parede: ocupa a parede norte inteira (do banheiro até o canto) e a parede leste.
# A estrutura suspensa do bar antigo (taças, aço, luminárias) e as vitrines vieram para cá.
WN, WE = -55.7, 49.7             # face da parede norte e da parede leste
CNZ = (WN + 2.45, WN + 3.85)     # balcão do braço norte (z)
CEX = (WE - 3.85, WE - 2.45)     # balcão do braço leste (x)
XB0, ZB1 = 22.05, -34.0          # começo do bar junto à parede do banheiro / fim do braço leste


def pendant_down(x, z, y, col):
    """v54: luminária que também ilumina para baixo (luz fraca sobre a bancada) e mostra o foco aceso por baixo"""
    pendant(x, z, CLs, y + 3.3, col)
    light(x, y + 3.0, z, CY if col == 'cyan' else MG, 1.3, 7.0)
    light(x, y + 2.8, z, (1.0, .8, .55), 1.0, 6.0)
    fl(x - .26, x + .26, y + 3.265, y + 3.295, z - .26, z + .26, 'neon_warm', s=1)        # foco aceso sob a luminária


def bar_north():
    y = DK
    fl(22.0, 49.6, y, y + .045, ZH0 + .4, -33.9, 'carpet', s=3, sub=8)
    fl(22.4, 47.6, y, y + .07, WN + .12, CNZ[0] - .05, 'rstage', s=2, sub=6)               # piso de quem serve (braço norte)
    fl(CEX[1] + .05, WE - .5, y, y + .07, WN + .12, ZB1, 'rstage', s=2, sub=6)              # piso de quem serve (braço leste)
    _bw('z', WN, XB0, WE - .62, y, 1)                                                          # parede de bebidas na parede norte
    _bw('x', WE, WN + .62, ZB1, y, 2)                                                          # parede de bebidas na parede leste
    counter(23.0, CEX[1], CNZ[0], CNZ[1], 'mag', '+z', y)
    counter(CEX[0], CEX[1], CNZ[0], ZB1, 'mag', '-x', y)
    for j in range(13): stool(43.1 - j * 1.5, CNZ[1] + 1.0, y, .72, 'mag' if j % 2 == 0 else 'cyan')
    for j in range(9): stool(CEX[0] - 1.0, -36.0 - j * 1.5, y, .72, 'cyan' if j % 2 == 0 else 'mag')
    # --- cobertura suspensa (veio do bar antigo): estrutura de aço, taças penduradas, chopeiras, luminárias
    zb, zf = CNZ[0] - 1.5, CNZ[1] + .5
    for z in (zb, zf): beam((23.2, y + 4.1, z), (CEX[1] - .2, y + 4.1, z), .05, 'rpipe')
    for xx in (23.2, 29.6, 36.0, 42.4, CEX[1] - .2): beam((xx, y + 4.1, zb), (xx, y + 4.1, zf), .04, 'rpipe')
    for xx in (23.2, 36.0, CEX[1] - .2):
        for z in (zb, zf): tube(xx, z, y + 4.1, CLs, .02, 'rpipe', 4)
    N(23.4, CEX[1] - .4, y + 4.04, y + 4.08, zb - .05, zb + .02, 'cyan'); N(23.4, CEX[1] - .4, y + 4.04, y + 4.08, zf - .02, zf + .05, 'mag')
    xb, xf = CEX[1] + 1.5, CEX[0] - .5
    for xx in (xb, xf): beam((xx, y + 4.1, WN + 1.2), (xx, y + 4.1, ZB1 - .3), .05, 'rpipe')
    for zz in (-50.0, -42.0, ZB1 - .3): beam((xf, y + 4.1, zz), (xb, y + 4.1, zz), .04, 'rpipe')
    for zz in (-50.0, ZB1 - .3):
        for xx in (xb, xf): tube(xx, zz, y + 4.1, CLs, .02, 'rpipe', 4)
    N(xb - .02, xb + .05, y + 4.04, y + 4.08, WN + 1.4, ZB1 - .5, 'cyan'); N(xf - .05, xf + .02, y + 4.04, y + 4.08, WN + 1.4, ZB1 - .5, 'mag')
    glass_rack(24.0, 34.5, CNZ[0] - .5, y + 3.95); glass_rack(36.0, 46.5, CNZ[0] - .5, y + 3.95)
    glass_rack_z(-52.0, -44.5, CEX[1] + .5, y + 3.95); glass_rack_z(-43.0, -35.5, CEX[1] + .5, y + 3.95)
    for xx in (27.0, 35.0, 43.0): taps(xx, (CNZ[0] + CNZ[1]) / 2 + .3, y, 'mag')
    for zz in (-48.0, -40.0): taps((CEX[0] + CEX[1]) / 2, zz, y, 'cyan')
    for k, xx in enumerate((25.0, 29.5, 34.0, 38.5, 43.0)): pendant_down(xx, zf, y, 'mag' if k % 2 == 0 else 'cyan')
    for k, zz in enumerate((-37.0, -41.5, -46.0, -50.5)): pendant_down(xf, zz, y, 'cyan' if k % 2 == 0 else 'mag')
    for (r, c, n) in ((1.6, 'neon_mag', 32), (1.1, 'neon_cyan', 26), (.6, 'neon_mag', 20)): vring(36.0, y + 6.8, WN + .14, r, c, n, .06)
    chandelier(35.0, -45.0, y + 8.0, 2.0, 'mag', y + 14.0)
    # --- mesas e cadeiras no meio, de frente para os balcões
    for i, xx in enumerate((25.6, 29.6, 33.6, 37.6, 41.6)):
        for j, zz in enumerate((-47.5, -43.5)): mesa(xx, zz, ('mag', 'cyan')[(i + j) % 2], y)
    for i, xx in enumerate((33.6, 37.6, 41.6)):                     # v55: preenche o sul do bar, longe do caminho
        for j, zz in enumerate((-39.5, -35.7)): mesa(xx, zz, ('cyan', 'mag')[(i + j) % 2], y)
    for (xx, zz, c) in ((28.0, WN + 3.0, CY), (38.0, WN + 3.0, MG), (46.0, -48.0, CY), (46.0, -40.0, MG), (33.0, -44.0, PU), (41.0, -44.0, PU)): light(xx, y + 3.8, zz, c, 1.1, 12)
    reg('bar-N', XB0, WE - .5, WN, CNZ[1] + .1); reg('bar-L', CEX[0] - .1, WE - .5, WN, ZB1)


# ---------------------------------------------------------------- v41: LED de cada degrau alternando ciano / magenta (como a bancada do bar)
def _patch_steps():
    src = inspect.getsource(S5.flight)
    assert src.count("'neon_cyan',sol=False)") == 2
    src = src.replace("'neon_cyan',sol=False)", "'neon_path',sol=False)")
    exec(compile(src, 'flight_led', 'exec'), S5.__dict__)
    src = inspect.getsource(S5.stairs_side)
    assert src.count("'neon_cyan',sol=False)") == 1
    src = src.replace("'neon_cyan',sol=False)", "'neon_path',sol=False)")
    exec(compile(src, 'stairs_side_led', 'exec'), S5.__dict__)


_patch_steps()


def _patch_fence():
    src = inspect.getsource(S5.fence)
    assert src.count("'neon_cyan'") == 2
    src = src.replace("'neon_cyan'", "'neon_path'")
    exec(compile(src, 'fence_led', 'exec'), S5.__dict__)


_patch_fence()

# ---------------------------------------------------------------- caminho de pedra (sem luz, só um pouco acima do piso)
def build_net():
    net(-3.2, 3.2, 35.1, 54.6)                       # da rua até a passagem de frente
    net(-39.6, 39.6, 31.9, 35.1)                     # passagem da frente (de lado a lado)
    net(-12.2, 12.2, 20.0, 23.0)                     # atrás da parede-vitrine
    net(-3.0, 3.0, 17.6, 20.0)                       # entrada da pista
    net(-29.9, 29.9, -38.9, -35.5)                   # corredor atrás do palco
    net(-3.0, 3.0, -40.0, -38.9)                     # porta dos banheiros
    net_sym(9.0, 12.2, 23.0, 31.9)                   # sobe ao lado da parede-vitrine
    net_sym(36.4, 39.6, -23.0, 31.9)                 # meio de cada lado, entre as mesas
    net_sym(26.04, 39.6, -26.0, -23.0)               # até as escadas do palco
    net_sym(26.9, 29.9, -35.5, -26.0)                # contorna o bar e vai ao corredor dos banheiros
    net_sym(18.7, 36.4, .5, 4.5)                     # até a pista
    net_sym(39.6, 49.7, -6.2, -2.75)                 # até a escada do camarote


def _sub(lo, hi, covers):
    segs = [(lo, hi)]
    for (a, b) in covers:
        out = []
        for (s, e) in segs:
            if b <= s or a >= e: out.append((s, e)); continue
            if a > s: out.append((s, a))
            if b < e: out.append((b, e))
        segs = out
    return [(s, e) for (s, e) in segs if e - s > .02]


def _boundary():
    """contorno da união dos retângulos do caminho: segmentos horizontais (a, b, z) e verticais (x, a, b), já emendados"""
    xs = sorted({v for r in NET for v in (r[0], r[1])}); zs = sorted({v for r in NET for v in (r[2], r[3])})
    def cov(i, j):
        if i < 0 or j < 0 or i >= len(xs) - 1 or j >= len(zs) - 1: return False
        cx = (xs[i] + xs[i + 1]) / 2; cz = (zs[j] + zs[j + 1]) / 2
        return any(r[0] <= cx <= r[1] and r[2] <= cz <= r[3] for r in NET)
    hs = []; vs = []
    for j in range(len(zs)):
        run = None
        for i in range(len(xs) - 1):
            if cov(i, j - 1) != cov(i, j): run = (run[0] if run else xs[i], xs[i + 1])
            elif run: hs.append((run[0], run[1], zs[j])); run = None
        if run: hs.append((run[0], run[1], zs[j]))
    for i in range(len(xs)):
        run = None
        for j in range(len(zs) - 1):
            if cov(i - 1, j) != cov(i, j): run = (run[0] if run else zs[j], zs[j + 1])
            elif run: vs.append((xs[i], run[0], run[1])); run = None
        if run: vs.append((xs[i], run[0], run[1]))
    return hs, vs


def draw_net():
    """caminho de pedra + neon contínuo no contorno, cor animada no shader (v41)"""
    h = .075; w = .12; HW = .95; hy = DK + h + .012; y0 = DK + .02; y1 = DK + h + .05
    for (x0, x1, z0, z1) in NET:
        box(x0, x1, DK, DK + h, z0, z1, 'trilha', top='trilha', s=3, sol=False, sub=8)

    hs, vs = _boundary()
    cnt = [0]
    def pieces(a, b):
        a -= w / 2; b += w / 2; n = max(1, int(round((b - a) / 1.2)))
        for k in range(n):
            yield a + (b - a) * k / n, a + (b - a) * (k + 1) / n, cnt[0] % 2
            cnt[0] += 1
    for (a, b, z) in hs:
        if b - a < .02: continue
        for (p0, p1, c) in pieces(a, b):
            fl(p0, p1, y0, y1, z - w / 2, z + w / 2, 'neon_path', s=2)
            gen.quad('+halo_path', (p0, hy, z - HW / 2), (p1 - p0, 0, 0), (0, 0, HW), (0, 1, 0), fit=True, sub=4.0)
    for (xx, a, b) in vs:
        if b - a < .02: continue
        for (p0, p1, c) in pieces(a, b):
            fl(xx - w / 2, xx + w / 2, y0, y1, p0, p1, 'neon_path', s=2)
            gen.quad('+halo_path', (xx - HW / 2, hy, p0), (0, 0, p1 - p0), (HW, 0, 0), (0, 1, 0), fit=True, sub=4.0)
    print('contorno do caminho: %d horizontais, %d verticais' % (len(hs), len(vs)))


def path_lights():
    """luz ciano ao longo do eixo do caminho: clareia o piso, as mesas e as cadeiras em volta (entra DEPOIS do club_pass, não esquenta)"""
    seen = set(); n = 0
    for (x0, x1, z0, z1) in NET:
        along_x = (x1 - x0) >= (z1 - z0)
        L = (x1 - x0) if along_x else (z1 - z0)
        k = max(1, int(round(L / 3.4)))
        for i in range(k):
            f = (i + .5) / k
            x = (x0 + x1) / 2 if not along_x else x0 + (x1 - x0) * f
            z = (z0 + z1) / 2 if along_x else z0 + (z1 - z0) * f
            key = (round(x / 1.5), round(z / 1.5))
            if key in seen: continue
            seen.add(key); light(x, DK + .9, z, (.25, .92, 1.0), .22, 4.5); n += 1
    print('luzes do caminho', n)


# ---------------------------------------------------------------- lado leste do andar de baixo
def cluster(x, z, y, h=1.45, track=True):
    """mesa com 4 cadeiras sobre um tapete de friso dourado"""
    rug(x - h, x + h, z - h, z + h, y, 'carpet')
    mesa(x, z, 'mag', y, track=track)


# ---------------------------------------------------------------- v50: booths em U e balcões de apoio voltados para a pista/palco
_BACK = {'-x': 'e', '-z': 's'}; _POS = {'-x': 's', '-z': 'e'}; _NEG = {'-x': 'n', '-z': 'w'}
HW = 2.4                                                     # meia largura de um booth


def _fr(face, cx, cz, d0, d1, l0, l1):
    """d: da frente (aberta, virada para a pista) para o fundo; l: lateral. devolve x0, x1, z0, z1"""
    if face == '-x': xs = (cx + d0, cx + d1); zs = (cz + l0, cz + l1)
    else: xs = (cx + l0, cx + l1); zs = (cz + d0, cz + d1)
    return min(xs), max(xs), min(zs), max(zs)


# ---------------------------------------------------------------- v57: sofás refinados (peça única, capitonê, almofadas), mesa redonda e lounge virado para a pista
def _W(face, cx, cz):
    """quadro local: l = lateral, d = da frente (aberta, virada para a pista) para o fundo"""
    def mp(l0, l1, d0, d1):
        if face == '-x': xs = (cx + d0, cx + d1); zs = (cz + l0, cz + l1)
        elif face == '+x': xs = (cx - d1, cx - d0); zs = (cz + l0, cz + l1)
        elif face == '-z': xs = (cx + l0, cx + l1); zs = (cz + d0, cz + d1)
        else: xs = (cx + l0, cx + l1); zs = (cz - d1, cz - d0)
        return min(xs), max(xs), min(zs), max(zs)

    def B(l0, l1, y0, y1, d0, d1, tex, top=None, s=1):
        x0, x1, z0, z1 = mp(l0, l1, d0, d1); fl(x0, x1, y0, y1, z0, z1, tex, top, s)

    def Nn(l0, l1, y0, y1, d0, d1, c):
        x0, x1, z0, z1 = mp(l0, l1, d0, d1); N(x0, x1, y0, y1, z0, z1, c)

    def S(l0, l1, y0, y1, d0, d1):
        x0, x1, z0, z1 = mp(l0, l1, d0, d1); solid(x0, x1, y0, y1, z0, z1)
    return B, Nn, S, mp


BK = .24                                   # espessura do encosto


def _base3(B, S, l0, l1, d0, d1, y):
    B(l0 + .05, l1 - .05, y, y + .1, d0 + .05, d1 - .05, 'rfascia')          # rodapé recuado (sombra)
    B(l0, l1, y + .1, y + .36, d0, d1, 'rmetal', top='rmetal', s=2)          # caixa do assento
    S(l0, l1, y, y + .5, d0, d1)


def _cush3(B, l0, l1, d0, d1, y, vt, axis):
    L = (l1 - l0) if axis == 'l' else (d1 - d0); n = max(1, int(round(L / .95))); w = L / n
    for i in range(n):
        a, b = i * w + .012, (i + 1) * w - .012
        ll, dd = ((l0 + a, l0 + b), (d0, d1)) if axis == 'l' else ((l0, l1), (d0 + a, d0 + b))
        B(ll[0], ll[1], y + .36, y + .47, dd[0], dd[1], vt, top=vt)                  # almofada do assento
        B(ll[0] + .025, ll[1] - .025, y + .47, y + .53, dd[0] + .025, dd[1] - .025, vt, top=vt)   # topo abaulado


def _back3(B, l0, l1, d0, d1, y, vt, axis):
    """encosto capitonê: miolo escuro com painéis de veludo separados por frisos, rolo no topo e vivo dourado"""
    L = (l1 - l0) if axis == 'l' else (d1 - d0); n = max(1, int(round(L / .3))); w = L / n
    if axis == 'l': B(l0, l1, y + .5, y + 1.0, d0 + .03, d1 - .03, 'rfascia')
    else: B(l0 + .03, l1 - .03, y + .5, y + 1.0, d0, d1, 'rfascia')
    for i in range(n):
        a, b = i * w + .008, (i + 1) * w - .008
        if axis == 'l': B(l0 + a, l0 + b, y + .53, y + 1.0, d0, d1, vt, top=vt)
        else: B(l0, l1, y + .53, y + 1.0, d0 + a, d0 + b, vt, top=vt)
    if axis == 'l':
        B(l0, l1, y + 1.0, y + 1.07, d0 - .012, d1 + .012, vt, top=vt)
        B(l0 + .02, l1 - .02, y + 1.07, y + 1.11, d0 + .02, d1 - .02, vt, top=vt)
        B(l0, l1, y + 1.0, y + 1.016, d0 - .02, d1 + .02, 'gold')
    else:
        B(l0 - .012, l1 + .012, y + 1.0, y + 1.07, d0, d1, vt, top=vt)
        B(l0 + .02, l1 - .02, y + 1.07, y + 1.11, d0 + .02, d1 - .02, vt, top=vt)
        B(l0 - .02, l1 + .02, y + 1.0, y + 1.016, d0, d1, 'gold')


def _arm3(B, a, b, d0, d1, y, vt):
    B(a, b, y + .36, y + .7, d0, d1, vt, top=vt)
    B(a - .012, b + .012, y + .7, y + .75, d0 - .012, d1, vt, top=vt)
    B(a + .02, b - .02, y + .75, y + .765, d0 + .01, d1 - .01, 'gold')


def sofa_line(B, Nn, S, l0, l1, d0, d1, y, col, arms=True):
    """sofá reto: caixa, almofadas, encosto capitonê, braços redondos e almofadas soltas"""
    vt = vtex(col); alt = vtex('cyan' if vt == 'velvet' else 'mag'); nc = 'cyan' if col == 'mag' else 'mag'
    ad = .2 if arms else 0
    _base3(B, S, l0, l1, d0, d1, y)
    Nn(l0 + .12, l1 - .12, y + .06, y + .09, d0 + .02, d0 + .05, nc)                 # luz embaixo, na frente
    B(l0 + .02, l1 - .02, y + .335, y + .36, d0 - .012, d0, 'gold')                    # friso dourado na frente
    _cush3(B, l0 + ad, l1 - ad, d0 + .0, d1 - BK, y, vt, 'l')
    _back3(B, l0, l1, d1 - BK, d1, y, vt, 'l')
    if arms:
        for (a, b) in ((l0, l0 + ad), (l1 - ad, l1)): _arm3(B, a, b, d0, d1 - BK, y, vt)
    W = l1 - l0 - 2 * ad
    for pl in ((l0 + ad + .08,), (l0 + ad + .08, l1 - ad - .48))[1 if W > 1.8 else 0]:
        B(pl, pl + .4, y + .53, y + .93, d1 - BK - .13, d1 - BK, alt, top=alt)
        B(pl + .01, pl + .39, y + .53, y + .56, d1 - BK - .135, d1 - BK - .13, 'gold')


def disc(x, z, y, r, tex, seg=16):
    v, i = gen.B(tex); b = len(v)
    v.append([x, y, z, 0, 1, 0, .5, .5])
    for k in range(seg + 1):
        a = 2 * math.pi * k / seg; v.append([x + r * math.cos(a), y, z + r * math.sin(a), 0, 1, 0, .5 + .5 * math.cos(a), .5 + .5 * math.sin(a)])
    for k in range(seg): i.extend((b, b + 2 + k, b + 1 + k))


def table_round(x, z, y, tr, col):
    """mesa de centro redonda: tampo de pedra com aro dourado, coluna de aço, luz fraca por baixo, bandeja com dois copos"""
    nc = 'neon_' + ('mag' if col == 'mag' else 'cyan')
    cylv(x, z, y, y + .04, tr * .62, 'gold', 16, s=1); cylv(x, z, y + .04, y + .36, .08, 'rmetal', 8, s=1)
    cylv(x, z, y + .30, y + .34, tr - .04, nc, 16, s=1)
    cylv(x, z, y + .34, y + .40, tr, 'rstage', 16, s=1); cylv(x, z, y + .395, y + .415, tr + .015, 'gold', 16, s=1)
    disc(x, z, y + .415, tr, 'rstage', 16)
    disc(x, z, y + .42, .2, 'gold', 12)
    DR.tumbler(x - .08, y + .425, z + .03, 'amber'); DR.martini(x + .1, y + .425, z - .04, 'pink')
    solid(x - tr, x + tr, y, y + .42, z - tr, z + tr)


def booth(cx, cz, col, y0, face='-x', track=True, hw=HW):
    """booth em U de uma peça só (encostos contínuos, cantos fechados) sobre plataforma baixa, com mesa redonda folgada no meio"""
    B, Nn, S, mp = _W(face, cx, cz)
    px0, px1, pz0, pz1 = _fr(face, cx, cz, -1.9, 2.45, -hw, hw)
    box(px0, px1, y0, y0 + .22, pz0, pz1, 'rfascia', top='rmetal', s=2)
    rug(px0 + .12, px1 - .12, pz0 + .12, pz1 - .12, y0 + .22, 'carpet')
    y = y0 + .26; vt = vtex(col); alt = vtex('cyan' if vt == 'velvet' else 'mag'); nc = 'cyan' if col == 'mag' else 'mag'
    W = hw - .3; sw = .9
    for (l0, l1, d0, d1) in ((-W, W, 1.35, 2.25), (W - sw, W, -1.0, 1.35), (-W, -(W - sw), -1.0, 1.35)): _base3(B, S, l0, l1, d0, d1, y)
    _cush3(B, -(W - BK), W - BK, 1.35, 2.25 - BK, y, vt, 'l')
    _cush3(B, W - sw, W - BK, -.8, 1.35, y, vt, 'd'); _cush3(B, -(W - BK), -(W - sw), -.8, 1.35, y, vt, 'd')
    _back3(B, -(W - BK), W - BK, 2.25 - BK, 2.25, y, vt, 'l')
    _back3(B, W - BK, W, -1.0, 2.25, y, vt, 'd'); _back3(B, -W, -(W - BK), -1.0, 2.25, y, vt, 'd')
    for (a, b) in ((W - sw, W - BK), (-(W - BK), -(W - sw))): B(a, b, y + .36, y + .72, -1.0, -.8, vt, top=vt); B(a, b, y + .72, y + .74, -1.0, -.8, 'gold')   # fim arredondado do braço
    # frisos dourados e luz fraca por baixo, só nas faces voltadas ao centro
    B(W - sw - .012, W - sw, y + .335, y + .36, -.98, 1.35, 'gold'); B(-(W - sw), -(W - sw) + .012, y + .335, y + .36, -.98, 1.35, 'gold')
    B(-(W - sw), W - sw, y + .335, y + .36, 1.35 - .012, 1.35, 'gold')
    Nn(W - sw + .02, W - sw + .05, y + .06, y + .09, -.9, 1.3, nc); Nn(-(W - sw) - .05, -(W - sw) - .02, y + .06, y + .09, -.9, 1.3, nc)
    Nn(-(W - sw) + .05, W - sw - .05, y + .06, y + .09, 1.37, 1.40, nc)
    # almofadas soltas (cor oposta) junto ao encosto
    for (a, b) in ((W - BK - .13, W - BK),): B(a, b, y + .53, y + .93, .35, .75, alt, top=alt)
    B(-(W - BK), -(W - BK) + .13, y + .53, y + .93, .35, .75, alt, top=alt)
    for ll in (-(W * .55), W * .55 - .4): B(ll, ll + .4, y + .53, y + .93, 2.25 - BK - .13, 2.25 - BK, alt, top=alt)
    gap = 2 * (W - sw)
    x0, x1, z0, z1 = mp(0, 0, .35, .35)
    table_round(x0, z0, y, min(.5, gap / 2 - .3), col)
    if track: reg('booth', px0, px1, pz0, pz1)


def lounge_pod(cx, cz, col, y, face, span=3.4):
    """v57: sofá e duas poltronas na MESMA linha, todos virados para a pista, mesa redonda na frente; sem postes de luz"""
    B, Nn, S, mp = _W(face, cx, cz)
    rug(cx - span, cx + span, cz - span * .9, cz + span * .9, y, 'carpet')
    oc = 'cyan' if col == 'mag' else 'mag'; y = y + .04
    sofa_line(B, Nn, S, -1.6, 1.6, 2.1, 3.1, y, col)
    for s in (-1, 1): sofa_line(B, Nn, S, s * 2.2 - .55, s * 2.2 + .55, 2.1, 3.1, y, oc)
    x0, x1, z0, z1 = mp(0, 0, .9, .9)
    table_round(x0, z0, y, .55, col)
    reg('pod', cx - span, cx + span, cz - span * .9, cz + span * .9)


def ground_east():
    """v51: sem plantas, sem mesas e sem balcão de apoio: só sofás (booths em U voltados para a pista/palco em duas colunas)"""
    y = Y0
    fl(26.0, 49.7, DK, y, ZW, 41.4, 'carpet', s=5, sub=8)
    IX, OX = 33.5, 43.7
    cc = ('mag', 'cyan')
    inner = (-19.7, -13.9, -8.1, -2.3, 7.4, 13.3, 22.7, 28.6)
    outer = (-20.2, -14.4, -9.1, 0.15, 5.95, 11.75, 17.55, 23.35, 29.15)
    for i, z in enumerate(inner): booth(IX, z, cc[i % 2], y, '-x')
    for i, z in enumerate(outer): booth(OX, z, cc[(i + 1) % 2], y, '-x')
    # entrada do clube: sofás pequenos virados para a pista (no lugar das mesas)
    for i, xx in enumerate((29.0, 33.2)): booth(xx, 38.4, cc[i % 2], y, '-z', hw=1.8)
    for i, xx in enumerate((42.4, 46.4)): booth(xx, 38.4, cc[(i + 1) % 2], y, '-z', hw=1.8)
    for i, z in enumerate(inner):
        if i % 2 == 0: chandelier(IX + .05, z, CLs - 1.3, 1.5, cc[i % 2], CLs)
    for i, z in enumerate(outer):
        if i % 2 == 1: chandelier(OX + .05, z, CLs - 1.3, 1.5, cc[(i + 1) % 2], CLs)
    for (x, z, c) in ((31.0, 4.0, PU), (31.0, 17.8, MG), (41.0, 17.8, CY), (38.0, -3.0, PU), (46.0, 4.0, PU), (31.0, -14.2, CY), (45.0, -14.2, MG), (31.0, 38.2, MG), (44.2, 38.2, CY)):
        light(x, DK + 4.6, z, c, 1.0, 12)
    reg('escada', 46.5, 50.0, -2.8, 20.8)
    # v57: molduras de neon discretas na parede leste (só nos trechos sem escada), para não deixar o espaço vazio
    xw = 49.64
    for k, zc in enumerate((-21.6, -17.2, -12.8, -8.4, 25.6, 30.0, 34.4)):
        c = ('cyan', 'mag')[k % 2]; y0, y1 = DK + 1.6, DK + 3.6; w = 1.6
        N(xw, xw + .05, y0, y0 + .05, zc - w, zc + w, c); N(xw, xw + .05, y1 - .05, y1, zc - w, zc + w, c)
        N(xw, xw + .05, y0, y1, zc - w, zc - w + .05, c); N(xw, xw + .05, y0, y1, zc + w - .05, zc + w, c)
        N(xw, xw + .04, DK + 2.55, DK + 2.6, zc - w + .45, zc + w - .45, 'mag' if c == 'cyan' else 'cyan')


# ---------------------------------------------------------------- entrada
def divider():
    """parede-vitrine em frente à porta: ninguém vê a pista da entrada; o caminho dá a volta pelos lados"""
    x0, x1, z0, z1 = -8.5, 8.5, 30.0, 30.6
    box(x0, x1, DK, DK + 5.6, z0, z1, 'wall_slat', top='rmetal', s=3)
    fl(x0 - .3, x1 + .3, DK, DK + .55, z0 - .2, z1 + .2, 'rfascia', 'rmetal', s=2)
    fl(x0 - .3, x1 + .3, DK + 5.6, DK + 5.84, z0 - .2, z1 + .2, 'rfascia', 'rmetal', s=2)
    for (za, zb) in ((z1, z1 + .05), (z0 - .05, z0)): fl(x0 + .5, x1 - .5, DK + 1.1, DK + 4.7, za, zb, 'wall_mirror', s=2)
    for k, xx in enumerate((x0 + .35, x1 - .35)):
        for (za, zb) in ((z1 + .05, z1 + .1), (z0 - .1, z0 - .05)): N(xx - .05, xx + .05, DK + .7, DK + 5.4, za, zb, ('cyan', 'mag')[k])
    for (za, zb) in ((z1 + .05, z1 + .1), (z0 - .1, z0 - .05)):
        N(x0 + .35, x1 - .35, DK + .72, DK + .78, za, zb, 'cyan'); N(x0 + .35, x1 - .35, DK + 5.18, DK + 5.24, za, zb, 'mag')
        for xx in (-1.6, 1.6): N(xx - .03, xx + .03, DK + 1.1, DK + 4.7, za, zb, 'cyan' if xx < 0 else 'mag')
    for xx, c1, c2 in ((-4.6, 'neon_cyan', 'neon_mag'), (4.6, 'neon_mag', 'neon_cyan')):
        zz = z1 + .13
        vring(xx, DK + 2.9, zz, 1.7, c1, 32, .06); vring(xx, DK + 2.9, zz, 1.15, c2, 28, .05); vring(xx, DK + 2.9, zz, .6, c1, 20, .045)
        for k in range(8):
            a_ = k * math.pi / 4 + math.pi / 8
            beam((xx + .7 * math.cos(a_), DK + 2.9 + .7 * math.sin(a_), zz), (xx + 1.1 * math.cos(a_), DK + 2.9 + 1.1 * math.sin(a_), zz), .035, c2)
    art('graffiti', -4.6, DK + 2.9, z0 - .12, 4.4, 3.0, '-z'); art('graffiti2', 4.6, DK + 2.9, z0 - .12, 4.4, 3.0, '-z')
    for xx in (-6.9, 6.9, 0.0): sconce(xx, DK + 4.9, z1 + .1, '+z', 'mag' if xx >= 0 else 'cyan') if False else None
    light(0, DK + 4.5, 32.6, MG, 1.3, 12); light(-5, DK + 4.5, 27.0, CY, 1.0, 10); light(5, DK + 4.5, 27.0, MG, 1.0, 10)


def fountain(x, z):
    cylv(x, z, DK, DK + .5, 2.0, 'rstage', 24, s=2); cylv(x, z, DK + .46, DK + .56, 2.12, 'gold', 24, s=1)
    cylv(x, z, DK + .5, DK + .53, 1.85, 'caustic', 24, s=2)
    ring(x, z, DK + .6, 1.55, 'neon_cyan', 28, .03)
    cylv(x, z, DK + .5, DK + 1.05, .5, 'rfascia', 12, s=1); cylv(x, z, DK + 1.05, DK + 1.1, .62, 'gold', 12, s=1)
    for k in range(7):
        a = k * 2 * math.pi / 7
        beam((x, DK + 1.1, z), (x + 1.0 * math.cos(a), DK + 2.1 + .25 * (k % 2), z + 1.0 * math.sin(a)), .045, 'neon_cyan' if k % 2 else 'neon_mag')
    ring(x, z, DK + 2.15, 1.0, 'neon_mag', 24, .04)
    solid(x - 2.0, x + 2.0, DK, DK + .6, z - 2.0, z + 2.0)
    light(x, DK + 2.4, z, CY, 1.1, 10)


def foyer3():
    S10.floor(-26.0, 26.0, 19.0, ZH1, 'marble', h=.05, s=6)
    for (r, c) in ((5.0, 'neon_cyan'), (3.0, 'neon_mag'), (1.4, 'neon_cyan')): ring(0, 30, CLs - 1.4, r, c, 32, .1)
    for a in range(6): tube(4.5 * math.cos(a * 1.047), 30 + 4.5 * math.sin(a * 1.047), CLs - 1.4, CLs, .04, 'rpipe', 6)
    light(0, CLs - 2.5, 30, MG, 2.0, 18)
    for s, col in ((-1, 'cyan'), (1, 'mag')):                                       # monumentos de LED nos cantos da entrada
        mx, mz = 12.5 * s, 37.5; nt = 'neon_' + ('cyan' if col == 'cyan' else 'mag'); nt2 = 'neon_mag' if col == 'cyan' else 'neon_cyan'
        cylv(mx, mz, DK, DK + .5, 1.9, 'rstage', 24, s=2); cylv(mx, mz, DK + .46, DK + .56, 2.0, 'rfascia', 24, s=1)
        ring(mx, mz, DK + .6, 1.6, nt, 28, .04)
        cylv(mx, mz, DK + .5, DK + 1.1, .42, 'rfascia', 12, s=1); cylv(mx, mz, DK + 1.1, DK + 1.16, .6, 'rmetal', 12, s=1)
        vring(mx, DK + 2.5, mz, 1.0, nt, 32, .06); vring(mx, DK + 2.5, mz, .7, nt2, 24, .05)
        for k in range(24):                                                         # anel no plano z-y
            a0 = 2 * math.pi * k / 24; a1 = 2 * math.pi * (k + 1) / 24
            beam((mx, DK + 2.5 + math.sin(a0), mz + math.cos(a0)), (mx, DK + 2.5 + math.sin(a1), mz + math.cos(a1)), .05, nt2)
        tube(mx, mz, DK + 1.16, DK + 1.9, .05, 'rpipe', 8)
        solid(mx - 2.0, mx + 2.0, DK, DK + .6, mz - 2.0, mz + 2.0)
        bx0, bx1 = mx - 3.0, mx + 3.0                                               # banco de veludo com LED embaixo
        box(bx0, bx1, DK, DK + .4, 40.3, 41.5, 'rmetal', top='rmetal', s=2); fl(bx0 - .05, bx1 + .05, DK + .4, DK + .56, 40.3, 41.5, vtex(col), s=1)
        fl(bx0 - .05, bx1 + .05, DK + .56, DK + 1.0, 41.3, 41.5, vtex(col), s=1)
        N(bx0, bx1, DK + .08, DK + .13, 40.25, 40.3, col)
        light(mx, DK + 2.5, mz, CY if col == 'cyan' else MG, 1.2, 9)
    divider(); fountain(0.0, 26.0)
    for s in (-1, 1): pass
    lounge_pod(19.8, 26.6, 'cyan', DK + .05, '-x'); lounge_pod(-19.8, 26.6, 'mag', DK + .05, '+x')
    booth(19.8, 37.6, 'mag', DK + .05, '-z', track=False, hw=1.8); booth(-19.8, 37.6, 'cyan', DK + .05, '-z', track=False, hw=1.8)
    for (x, c) in ((-8, MG), (8, MG), (0, CY)): light(x, DK + 6, 24, c, 1.3, 14)
    light(0, DK + 6, 38, CY, 1.5, 14)
    # praça de fora
    zo = ZH1 + .6
    box(-18, 18, DK, DK + .03, ZH1, zo + 12.0, 'marble', top='marble', s=6, sol=False, sub=8)
    for k, x in enumerate((-15, 15)): S6.lamp(x, zo + 3.0, CC[k % 2])
    for x in (-10, 10): S6.bench_out(x, zo + 9.5)
    for zz in (zo + 2.0, zo + 4.5, zo + 7.0): rope(-3.8, zz, 'mag'); rope(3.8, zz, 'cyan')
    light(0, DK + 5, zo + 4, CY, 1.7, 18); light(0, DK + 9, ZH1 + 1.0, MG, 1.5, 14); light(-12, DK + 5, zo + 6, MG, 1.2, 12); light(12, DK + 5, zo + 6, CY, 1.2, 12)


# ---------------------------------------------------------------- conferência (nada atravessa nada, nada bloqueia o caminho)
def check():
    prob = []
    foot = list(FOOT) + [(n + ' (oeste)', -b, -a, c, d) for (n, a, b, c, d) in FOOT]
    for i, a in enumerate(foot):
        for b in foot[i + 1:]:
            if a[1] < b[2] - 1e-6 or b[1] < a[2] - 1e-6 or a[3] < b[4] - 1e-6 or b[3] < a[4] - 1e-6: continue
            prob.append('SOBREPOE: %s %s  x  %s %s' % (a[0], a[1:], b[0], b[1:]))
    m = .8
    for a in foot:
        for r in NET:
            if a[2] + m > r[0] and r[1] + m > a[1] and a[4] + m > r[2] and r[3] + m > a[3]: prob.append('NO CAMINHO: %s %s  x  caminho %s' % (a[0], a[1:], r))
    for b in gen.BLK:
        if b['y0'] > DK + 2.0 or b['h'] < DK + .3: continue
        x0, x1, z0, z1 = b['x'] - b['w'] / 2, b['x'] + b['w'] / 2, b['z'] - b['d'] / 2, b['z'] + b['d'] / 2
        for r in NET:
            if x1 > r[0] + .1 and r[1] - .1 > x0 and z1 > r[2] + .1 and r[3] - .1 > z0:
                prob.append('COLISAO NO CAMINHO: bloco x %.1f..%.1f z %.1f..%.1f (y0 %.2f h %.2f)  x  caminho %s' % (x0, x1, z0, z1, b['y0'], b['h'], r))
    return prob


# ---------------------------------------------------------------- montagem
# ---------------------------------------------------------------- estética de clube: neon só na pista, no palco e nos telões
CLUB_ZONE = (-27.0, 27.0, -42.0, 22.0)          # x0, x1, z0, z1: salão da pista + palco + telões (aqui o neon continua aceso)
WARM = np.array((1.0, .78, .52))


def _in_zone(x, z): return CLUB_ZONE[0] <= x <= CLUB_ZONE[1] and CLUB_ZONE[2] <= z <= CLUB_ZONE[3]


def club_pass():
    """fora do salão da pista/palco: as tiras de neon viram \"trim\" apagado (escuro) e as luzes coloridas viram luz quente e fraca"""
    for nm, nw in (('neon_cyan', 'trim_cyan'), ('neon_mag', 'trim_mag')):
        if nm not in gen.BAT: continue
        verts, idx = gen.BAT[nm]
        V = np.array(verts, float); I = np.array(idx, int).reshape(-1, 3)
        c = V[I][:, :, :3].mean(1); inz = np.array([_in_zone(p[0], p[2]) for p in c])
        for keep, name in ((inz, nm), (~inz, nw)):
            T = I[keep]; used = np.unique(T); mp = -np.ones(len(V), int); mp[used] = np.arange(len(used))
            gen.BAT[name] = [[list(r) for r in V[used]], [int(k) for k in mp[T].ravel()]]
        gen.GLOW[nm] = 1.0; gen.GLOW[nw] = 0.0
        print('neon', nm, 'no salão', int(inz.sum()), 'apagados', int((~inz).sum()))
    out = []
    for (x, y, z, col, I, R) in gen.LIGHTS:
        if not _in_zone(x, z):
            col = tuple(np.array(col) * .35 + WARM * .65 * max(col) * .9); I = I * .6
        out.append((x, y, z, col, I, R))
    gen.LIGHTS[:] = out


# ---------------------------------------------------------------- v43: sem piscina; o mezanino recua e termina antes da pista (z = ZF)
ZF = 19.0


def mezz4():
    for (a, b, c, d) in ((-24.0, 24.0, ZF, 42.0), (24.0, 50.0, ZF, 42.0), (-50.0, -24.0, ZF, 42.0)):
        box(a, b, CLs, UYc, c, d, 'rmetal', top='rdeck', s=5)
        box(a, b, UYc, UYc + .03, c, d, 'carpet', top='carpet', s=5, sol=False, sub=8)
    for s in (-1, 1):
        S5.flight('z', -2.75, 1, 29, .75, 11.0 / 29, DK, s * 48.2, 3.0, (True, True))        # escada que sobe ao mezanino
    gl_rail(-24.0, ZF + .1, 24.0, ZF + .1, UYc)                                              # guarda-corpo na nova borda da frente
    for s in (-1, 1):                                                                        # colunas sob as lajes
        for xx in (26.5, 33.0, 39.5): col_round(s * xx, 19.6, DK, CLs, .5, ('cyan', 'mag')[int(xx * 2) % 2])
    N(-24, 24, CLs + .1, CLs + .22, ZH1 - .07, ZH1, 'cyan')
    N(-24, 24, CLs + .1, CLs + .22, ZF - .02, ZF + .05, 'cyan')


def mezz_props4():
    """v50: mezanino sem plantas: balcão com bancos olhando a pista, uma fileira de booths em U virados para ela e, atrás, mesas e o bar"""
    y = UYc
    cc = ('cyan', 'mag')
    for k in range(-7, 8): booth(5.8 * k, 26.0, cc[k % 2], y, '-z', track=False)
    for k in range(0, 9):
        for s in (1, -1): booth(s * (2.3 + 4.6 * k), 32.0, cc[k % 2], y, '-z', track=False, hw=1.8)
    bar_counter(-12, 12, 38.4, 39.6, y, 'mag', 'x')
    backbar(-11.6, 11.6, 41.3, '-z', y, 'cyan', 3)
    for xx in np.arange(-10.5, 11, 1.5): stool(xx, 37.75, y, .72, 'mag')
    for xx in (-8.0, 0.0, 8.0): pendant(xx, 38.4, y + 4.6, y + 3.4, 'mag')
    for (x0, x1) in ((-21.5, -14.5), (14.5, 21.5)): sofa2(x0, x1, 38.6, 40.8, 'cyan', 's', y)
    for k in (-3, -2, -1, 0, 1, 2, 3):
        chandelier(11.6 * k, 26.0, y + 7.2, 1.6, cc[k % 2])
    for (x, z, c) in ((-30, 26, CY), (30, 26, MG), (-17, 26, MG), (17, 26, CY), (0, 26, PU), (-40, 33, MG), (40, 33, CY), (-20, 33, CY), (20, 33, MG), (-10, 37, CY), (10, 37, MG)):
        light(x, y + 3.5, z, c, 1.0, 13)



def build():
    S5.AMB = np.array((.145, .14, .155))                       # ambiente neutro (antes azulado/roxo)
    for k in list(gen.BAT): del gen.BAT[k]
    gen.GLOW.clear(); gen.BLK.clear(); gen.LIGHTS.clear(); gen.NEONLIGHT_BUDGET[0] = 0
    FOOT.clear(); NET.clear()
    S5.base()
    box(-64, -30, 0, DK, -46, 62, 'rmetal', top='rdeck', s=4)
    box(-30, 84, 0, DK, 34, 62, 'rmetal', top='rdeck', s=4)
    box(-64, 84, 0, DK, -64, -46, 'rmetal', top='rdeck', s=4)
    S10.floor(XH0, XH1, ZH0, ZH1, 'marble', h=.03, s=6)
    dance3(); [S5.fence(s * 19.2, 17.8, s * 19.2, 18.4) for s in (-1, 1)]; S5.stage_body(); S5.stairs_side(-1); S5.stairs_side(1); S5.side_rails(); S5.rig()
    shell3(); mezz4(); mezz_props4()
    mirror_copy(walls_east)
    mirror_copy(gallery_east2)
    mirror_copy(stairs_gate)
    mirror_copy(bar_north)
    wc_shell3(); mirror_copy(wc_room_e); wc_male_extra(); wc_female_extra(); wc_hall()
    mirror_copy(ground_east)
    foyer3()
    build_net(); draw_net()
    S10.facade(); S10.props_out()
    S10.ball(0.0, DK + 19.0, -2.0)
    light(0, 40, 0, (.5, .5, .8), .2, 90)
    S5.GLOW['rstage'] = .6; S5.GLOW['rfascia'] = .6
    gen.LIGHTS[:] = [(l[0], l[1], l[2], l[3], l[4] * .55, l[5]) for l in gen.LIGHTS]
    club_pass()
    # path_lights()   # v40: sem luz extra no caminho (andar de baixo escuro)
