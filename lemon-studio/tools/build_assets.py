#!/usr/bin/env python3
"""
Build the texture set for lemon-studio from a source photo.

For each source we emit three packed textures plus a meta file:

  albedo.png  RGBA  - (R,G,B) colour, (A) anti-aliased cutout alpha
  nrma.png    RGBA  - (R,G) micro normal xy, (B) cavity occlusion, (A) unused
  hsit.png    RGBA  - (R) low-frequency illuminant / 2, (G) pore height,
                      (B) silhouette thickness (0 at edge, 1 deep inside)

The illuminant channel lets the shader "de-light" the photo (divide out the
baked studio lighting) so a moving light re-lights it convincingly instead of
fighting the original capture.
"""
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WORK = os.path.join(HERE, ".work")


def load_rgb(path):
    """Decode any supported source to an HxWx3 uint8 array."""
    os.makedirs(WORK, exist_ok=True)
    if path.lower().endswith((".avif", ".webp")):
        png = os.path.join(WORK, os.path.basename(path) + ".png")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", path, png], check=True)
        path = png
    im = Image.open(path).convert("RGB")
    return np.asarray(im)


def luminance(rgb):
    return (0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2])


def alpha_from_background(rgb, sat_max, val_min):
    """Background = desaturated, connected to the border.

    Saturation is the reliable cue: the white/checkerboard studio backdrop and
    the soft cast shadow are both achromatic, while the fruit, leaf and stem all
    carry colour. Brightness only has to rule out a genuinely black backdrop.
    """
    a = rgb.astype(np.float32) / 255.0
    mx = a.max(axis=2)
    mn = a.min(axis=2)
    sat = np.where(mx > 1e-6, (mx - mn) / np.maximum(mx, 1e-6), 0.0)

    bgish = (sat < sat_max) & (mx > val_min)

    # keep only background regions that reach the frame edge
    lbl, n = ndi.label(bgish)
    if n:
        edge_labels = np.unique(np.concatenate([
            lbl[0, :], lbl[-1, :], lbl[:, 0], lbl[:, -1]]))
        bg = np.isin(lbl, edge_labels[edge_labels > 0])
    else:
        bg = bgish

    fg = ~bg
    # fill enclosed background holes (e.g. a bright highlight surrounded by rind)
    fg = ndi.binary_fill_holes(fg)

    # anti-aliased alpha from a signed distance field (+ = inside the subject)
    d_in = ndi.distance_transform_edt(fg)          # distance into the subject
    d_out = ndi.distance_transform_edt(~fg)        # distance out of it
    signed = d_in - d_out
    alpha = np.clip(signed / 1.6 + 0.5, 0.0, 1.0)
    return alpha.astype(np.float32), fg


def build(name, path, out_dir, sat_max=0.16, val_min=0.80, crop=True):
    rgb = load_rgb(path)
    h, w = rgb.shape[:2]
    alpha, fg = alpha_from_background(rgb, sat_max, val_min)

    if fg.mean() < 0.01:
        raise SystemExit(f"{name}: mask came out empty -- loosen sat/val thresholds")

    # --- de-lighting: low frequency illuminant, normalised to ~1 over the subject
    luma = luminance(rgb).astype(np.float32) / 255.0
    sigma = max(w, h) * 0.045
    illum = ndi.gaussian_filter(luma, sigma, mode="nearest")
    mean_in = float(np.median(illum[fg])) or 1.0
    illum_n = np.clip(illum / mean_in, 0.0, 2.0)

    # --- pore height: high pass of luminance (the rind's pebbled micro relief)
    luma_m = ndi.median_filter(luma, 3, mode="nearest")
    fine = ndi.gaussian_filter(luma_m, 2.2, mode="nearest")
    hp = luma_m - fine
    hp_s = float(np.percentile(np.abs(hp[fg]), 96)) or 1.0
    height = np.clip(0.5 + 0.5 * hp / (hp_s * 1.6), 0.0, 1.0)

    # --- micro normal from the height field (sobel), image space -> tangent space
    gy, gx = np.gradient(ndi.gaussian_filter(height, 0.8, mode="nearest"))
    scale = 6.0
    nx = -gx * scale
    ny = gy * scale            # image y runs down, normal map y runs up
    nz = np.ones_like(nx)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    nx, ny, nz = nx / ln, ny / ln, nz / ln

    # --- glare: broad, desaturated bright zones are the studio soft box baked
    #     into the photograph. Low-pass before measuring so the rind's own pale
    #     pitting is not mistaken for a highlight. Stored for the shader to
    #     subtract, which is what makes a *moving* highlight believable.
    sig_glare = max(w, h) * 0.028
    lum_lf = ndi.gaussian_filter(luma, sig_glare, mode="nearest")
    mx = rgb.max(axis=2).astype(np.float32) / 255.0
    mn = rgb.min(axis=2).astype(np.float32) / 255.0
    sat = np.where(mx > 1e-6, (mx - mn) / np.maximum(mx, 1e-6), 0.0)
    sat_lf = ndi.gaussian_filter(sat, sig_glare, mode="nearest")
    bright = np.clip((lum_lf - 0.70) / 0.20, 0.0, 1.0)
    desat = np.clip((0.70 - sat_lf) / 0.40, 0.0, 1.0)
    glare = np.clip(bright * desat, 0.0, 1.0)
    glare = ndi.gaussian_filter(glare, max(w, h) * 0.008, mode="nearest")
    glare = np.clip(glare * 1.8, 0.0, 1.0)

    # --- cavity occlusion: pixels below their local average are shadowed
    wide = ndi.gaussian_filter(height, 14.0, mode="nearest")
    cav = np.clip(wide - height, 0.0, 1.0)
    cav_s = float(np.percentile(cav[fg], 95)) or 1.0
    ao = np.clip(1.0 - 2.2 * cav / cav_s, 0.0, 1.0)

    # --- thickness: distance from the silhouette, normalised (the "dome" field)
    inside = alpha > 0.5
    d = ndi.distance_transform_edt(inside)
    d = ndi.gaussian_filter(d, 1.0, mode="nearest")
    thick = d / (d.max() or 1.0)
    thick = np.clip(thick / 0.85, 0.0, 1.0)

    # --- dome normal: inflate the silhouette into a rounded form so a lemon
    #     reads as a solid object when a light sweeps past rather than a flat
    #     card. Derived from a *blurred* mask squared: broad areas (the fruit)
    #     dome up, thin appendages (leaf, stem) stay nearly flat, which is what
    #     they are. A pure distance transform turns the leaf into a sausage.
    sigma_body = max(w, h) * 0.055
    body = ndi.gaussian_filter(alpha, sigma_body, mode="nearest")
    body = np.clip((body - body.min()) / max(body.max() - body.min(), 1e-6), 0.0, 1.0)
    D = body * body
    D /= max(D.max(), 1e-6)

    dgy, dgx = np.gradient(D)
    gmag = np.hypot(dgx, dgy)[inside] if inside.any() else np.array([1.0])
    gmax = float(np.percentile(gmag, 99.5)) or 1.0
    dome_gain = 2.6 / gmax
    dnx = -dgx * dome_gain
    dny = dgy * dome_gain
    dnz = np.ones_like(dnx)
    dl = np.sqrt(dnx * dnx + dny * dny + dnz * dnz)
    dnx, dny, dnz = dnx / dl, dny / dl, dnz / dl

    # --- straight-alpha colour with the white matte removed from the edges
    col = rgb.astype(np.float32) / 255.0
    a3 = alpha[..., None]
    col = np.clip((col - (1.0 - a3)) / np.maximum(a3, 1e-3), 0.0, 1.0)

    ys, xs = np.where(inside)
    bbox = [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]

    if crop:
        pad = 2
        x0 = max(bbox[0] - pad, 0)
        y0 = max(bbox[1] - pad, 0)
        x1 = min(bbox[2] + pad, w)
        y1 = min(bbox[3] + pad, h)
        sl = (slice(y0, y1), slice(x0, x1))
        col, alpha = col[sl], alpha[sl]
        nx, ny, ao = nx[sl], ny[sl], ao[sl]
        glare = glare[sl]
        illum_n, height, thick = illum_n[sl], height[sl], thick[sl]
        dnx, dny, dnz = dnx[sl], dny[sl], dnz[sl]

    os.makedirs(out_dir, exist_ok=True)
    H, W = alpha.shape

    rgba = np.dstack([col, alpha])
    Image.fromarray((rgba * 255 + 0.5).astype(np.uint8), "RGBA").save(
        os.path.join(out_dir, "albedo.png"), optimize=True)

    nrma = np.dstack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, ao, glare])
    Image.fromarray((nrma * 255 + 0.5).astype(np.uint8), "RGBA").save(
        os.path.join(out_dir, "nrma.png"), optimize=True)

    dome = np.dstack([dnx * 0.5 + 0.5, dny * 0.5 + 0.5, dnz * 0.5 + 0.5, np.ones_like(dnz)])
    Image.fromarray((dome * 255 + 0.5).astype(np.uint8), "RGBA").save(
        os.path.join(out_dir, "dome.png"), optimize=True)

    hsit = np.dstack([illum_n * 0.5, height, thick, np.ones_like(thick)])
    Image.fromarray((hsit * 255 + 0.5).astype(np.uint8), "RGBA").save(
        os.path.join(out_dir, "hsit.png"), optimize=True)

    # coverage ratio of the subject inside the cropped frame (for framing)
    cover = float((alpha > 0.5).mean())
    meta = {
        "name": name,
        "source": os.path.basename(path),
        "width": W,
        "height": H,
        "aspect": round(W / H, 6),
        "coverage": round(cover, 4),
    }
    with open(os.path.join(out_dir, "meta.json"), "w") as fh:
        json.dump(meta, fh, indent=1)

    print(f"{name:12s} {W}x{H}  coverage {cover*100:5.1f}%  glare {glare.max():.2f}  "
          f"illum mean {illum_n[alpha > 0.5].mean():.2f}  -> {out_dir}")
    return meta


def main():
    sources = [
        # name, file, sat_max, val_min
        ("best", os.path.join(ROOT, "..", "bestLemon.jpg"), 0.16, 0.35),
        ("third", os.path.join(ROOT, "..", "thirdBest.avif"), 0.16, 0.35),
        ("second", os.path.join(ROOT, "..", "secondBest.avif"), 0.16, 0.35),
    ]
    # actual filenames in the workspace
    actual = {
        "best": "bestLemon.jpg",
        "third": "thirdBest.avif",
        "second": "secondbest.avif",
    }
    out_root = os.path.join(ROOT, "assets")
    index = {}
    for name, _p, sat, val in sources:
        src = os.path.join(ROOT, "..", actual[name])
        if not os.path.exists(src):
            print(f"skip {name}: {src} missing")
            continue
        try:
            index[name] = build(name, src, os.path.join(out_root, name), sat, val)
        except SystemExit as e:
            print(f"FAIL {name}: {e}")
    with open(os.path.join(out_root, "index.json"), "w") as fh:
        json.dump(index, fh, indent=1)
    print("\nwrote", os.path.join(out_root, "index.json"))


if __name__ == "__main__":
    main()
