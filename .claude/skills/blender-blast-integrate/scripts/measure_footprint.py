"""measure_footprint.py — score a CG render against footage inside the footage's footprint.

Generalised from EdgeBench iteration 9 (cc_bench/work/measure_v2.py). Pure numpy + PIL.

SCORE a scene render against a truth render (truth = the footage window rendered alone, film
transparent, RGBA; alpha marks the footprint):

    python3 -I measure_footprint.py score --truth truth.png --ceil 0.824 scene_a.png [scene_b.png ...]

  * eye: left half of an SBS frame by default (--eye right | full)
  * footprint = truth alpha > 250 AND inside the fisheye image circle (--no-circle for rectilinear)
  * outside the footprint the truth is filled with the scene's own pixels, so SSIM windows that
    straddle the border compare like with like; the SSIM map is averaged inside the footprint only
  * strict  = Wang luminance SSIM (Gaussian 11, sigma 1.5) at full resolution, footprint-averaged
  * coarse  = the same SSIM on the footprint bbox box-downsampled --k times (default 8)
  * integration = coarse / --ceil  (PRIMARY; ceil from the calibrate mode below)

CALIBRATE the ceiling: what the real footage scores against ITSELF at another moment, at the
window's size. Drift-align first (phase correlation on --align-rows of the frame):

    python3 -I measure_footprint.py calibrate --size 373x372 --k 8 frame0.png frameA.png [frameB.png ...]

  Prints full-res and coarse SSIM of frame0 vs each other frame (aligned) plus two wrong-layout
  controls (mirror, 40 px vertical shift). Use the mean coarse value as --ceil. Frames are single-eye
  crops of the footage (e.g. ffmpeg -vf "select=eq(n\\,N),crop=iw/2:ih:0:0").
"""
import argparse
import json
import os

import numpy as np
from PIL import Image, ImageOps

W = np.array([0.299, 0.587, 0.114])


def _gauss(size=11, sigma=1.5):
    ax = np.arange(size) - size // 2
    g = np.exp(-(ax ** 2) / (2 * sigma ** 2))
    g /= g.sum()
    return np.outer(g, g)


def _filt(img, k):
    from numpy.lib.stride_tricks import sliding_window_view
    pad = k.shape[0] // 2
    p = np.pad(img, pad, mode="reflect")
    return np.einsum("ijkl,kl->ij", sliding_window_view(p, k.shape), k)


def ssim_map(t, s):
    tl, sl = t @ W, s @ W
    k = _gauss()
    C1, C2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    mt, ms = _filt(tl, k), _filt(sl, k)
    vt = _filt(tl * tl, k) - mt * mt
    vs = _filt(sl * sl, k) - ms * ms
    cv = _filt(tl * sl, k) - mt * ms
    return ((2 * mt * ms + C1) * (2 * cv + C2)) / ((mt * mt + ms * ms + C1) * (vt + vs + C2))


def _box(a, k):
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    return np.asarray(im.resize((max(8, im.width // k), max(8, im.height // k)), Image.BOX)).astype(np.float64)


def _eye(a, eye):
    if eye == "full":
        return a
    h = a.shape[1] // 2
    return a[:, :h] if eye == "left" else a[:, h:]


def _load(p, mode):
    Image.open(p).verify()
    return np.asarray(Image.open(p).convert(mode)).astype(np.float64)


def score(scene_png, truth_png, k=8, ceil=1.0, eye="left", circle=True):
    T = _eye(_load(truth_png, "RGBA"), eye)
    S = _eye(_load(scene_png, "RGB"), eye)
    H, Wd = T.shape[:2]
    mask = T[..., 3] > 250
    if circle:
        yy, xx = np.mgrid[:H, :Wd]
        mask &= np.hypot(yy - (H - 1) / 2, xx - (Wd - 1) / 2) < 0.493 * min(H, Wd)
    if not mask.any():
        raise SystemExit("empty footprint: is the truth RGBA with the window alpha?")
    Tc = np.where(mask[..., None], T[..., :3], S)
    smap = ssim_map(Tc, S)
    ys, xs = np.where(mask)
    r0, r1, c0, c1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    coarse = float(ssim_map(_box(Tc[r0:r1, c0:c1], k), _box(S[r0:r1, c0:c1], k)).mean())
    mse = float(np.mean((Tc[mask] - S[mask]) ** 2))
    return dict(scene=os.path.basename(scene_png), integration=round(coarse / ceil, 4), coarse_ssim=round(coarse, 4),
                k=k, strict_footprint_ssim=round(float(smap[mask].mean()), 4),
                footprint_psnr=round(10 * np.log10(255 ** 2 / mse), 2) if mse > 0 else 99.0,
                footprint_frac=round(float(mask.mean()), 4), bbox=[int(r0), int(r1), int(c0), int(c1)],
                rgb_truth=[round(float(v), 1) for v in Tc[mask].mean(0)],
                rgb_scene=[round(float(v), 1) for v in S[mask].mean(0)])


def _shift(a, b, rows):
    A = np.fft.fft2(a[:rows] - a[:rows].mean())
    B = np.fft.fft2(b[:rows] - b[:rows].mean())
    R = A * np.conj(B)
    R /= np.abs(R) + 1e-9
    c = np.fft.ifft2(R).real
    y, x = np.unravel_index(c.argmax(), c.shape)
    if y > c.shape[0] // 2:
        y -= c.shape[0]
    if x > c.shape[1] // 2:
        x -= c.shape[1]
    return int(y), int(x)


def calibrate(frames, size, k=8, align_rows=0.6):
    w, h = size
    ims = [Image.open(p).convert("RGB") for p in frames]
    L = [np.asarray(im.convert("L")).astype(float) for im in ims]
    rows = int(align_rows * L[0].shape[0])
    def win(im):
        m = 40  # trim edges so the alignment shift never exposes borders
        return np.asarray(im.crop((m, m, im.width - m, im.height - m)).resize((w, h), Image.LANCZOS)).astype(float)
    ref = win(ims[0])
    out = []
    for p, im, l in zip(frames[1:], ims[1:], L[1:]):
        best = None
        dy, dx = _shift(L[0], l, rows)
        for sgn in (1, -1):  # phase-correlation sign convention: keep whichever aligns better
            al = im.transform(im.size, Image.AFFINE, (1, 0, -sgn * dx, 0, 1, -sgn * dy))
            b = win(al)
            full = float(ssim_map(ref, b).mean())
            if best is None or full > best[0]:
                best = (full, float(ssim_map(_box(ref, k), _box(b, k)).mean()), (sgn * dy, sgn * dx))
        out.append(dict(frame=os.path.basename(p), shift=best[2], full_ssim=round(best[0], 4), coarse_ssim=round(best[1], 4)))
    mirror = np.asarray(ImageOps.mirror(Image.fromarray(ref.astype(np.uint8)))).astype(float)
    shifted = np.asarray(Image.fromarray(ref.astype(np.uint8)).transform((w, h), Image.AFFINE, (1, 0, 0, 0, 1, -40))).astype(float)
    ctrl = dict(mirror=round(float(ssim_map(_box(ref, k), _box(mirror, k)).mean()), 4),
                shift40=round(float(ssim_map(_box(ref, k), _box(shifted, k)).mean()), 4))
    ceil = round(float(np.mean([o["coarse_ssim"] for o in out])), 4)
    return dict(pairs=out, wrong_layout_controls=ctrl, suggested_ceil=ceil, k=k, size=[w, h])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("score")
    s.add_argument("--truth", required=True)
    s.add_argument("--k", type=int, default=8)
    s.add_argument("--ceil", type=float, default=1.0)
    s.add_argument("--eye", choices=["left", "right", "full"], default="left")
    s.add_argument("--no-circle", action="store_true")
    s.add_argument("scenes", nargs="+")
    c = sub.add_parser("calibrate")
    c.add_argument("--size", default="373x372", help="window bbox size WxH in the render")
    c.add_argument("--k", type=int, default=8)
    c.add_argument("frames", nargs="+", help="frame0 first, then later frames (single eye)")
    a = ap.parse_args()
    if a.cmd == "score":
        for p in a.scenes:
            print(json.dumps(score(p, a.truth, a.k, a.ceil, a.eye, not a.no_circle)))
    else:
        w, h = (int(v) for v in a.size.split("x"))
        print(json.dumps(calibrate(a.frames, (w, h), a.k), indent=1))
