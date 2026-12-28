#!/usr/bin/env python3
"""微信表情本地处理：抠图、对齐、配字、转 GIF、投稿图和规格检查。"""
import argparse, html, json, shutil, subprocess, sys, tempfile
from collections import deque
from pathlib import Path

try:
    import numpy as np
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
except ImportError:
    sys.exit("缺少依赖，请运行：python3 -m pip install Pillow numpy")

SIZE = 240
FONTS = [
    "~/Library/Fonts/NotoSansCJKsc-Black.otf", "/Library/Fonts/NotoSansCJKsc-Black.otf",
    "~/Library/Fonts/SourceHanSansSC-Heavy.otf", "C:/Windows/Fonts/SourceHanSansSC-Heavy.otf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc",
]


# ---------- 抠图 ----------
def cutout(im):
    """按四周实测的背景色抠图，并去掉边缘沾上的背景色。已有透明底的直接用。"""
    im = im.convert("RGBA")
    a = np.asarray(im).astype(np.float32)
    if (a[..., 3] < 10).mean() > 0.05:
        return im
    rgb = a[..., :3]
    edge = np.concatenate([rgb[:6].reshape(-1, 3), rgb[-6:].reshape(-1, 3),
                           rgb[:, :6].reshape(-1, 3), rgb[:, -6:].reshape(-1, 3)])
    bg = np.median(edge, axis=0)
    hi = int(bg.argmax())
    if bg.max() - bg.min() < 80:
        sys.exit(f"背景不是鲜明的纯色（实测 {bg.astype(int).tolist()}），请用纯绿或纯品红背景重新生成。")
    # 键色分量：背景越纯越接近 1，角色身上接近 0
    keys = [c for c in range(3) if bg[c] > bg.max() * 0.6]
    others = [c for c in range(3) if c not in keys]
    spill = rgb[..., keys].min(-1) - rgb[..., others].max(-1)
    full = float(bg[keys].min() - bg[others].max())
    k = np.clip(spill / full, 0, 1)
    alpha = 1 - np.clip((k - 0.12) / 0.62, 0, 1)
    out = rgb.copy()
    excess = np.maximum(spill, 0)
    for c in keys:
        out[..., c] -= excess
    res = np.dstack([np.clip(out, 0, 255), alpha * 255]).astype(np.uint8)
    return Image.fromarray(res)


def components(alpha, step):
    """缩小后找连通块，返回标签图和每块的 (面积, 中心x, 中心y)。"""
    small = alpha[::step, ::step] > 90
    h, w = small.shape
    lab = np.zeros((h, w), np.int32)
    info = {}
    n = 0
    for y0, x0 in zip(*np.nonzero(small)):
        if lab[y0, x0]:
            continue
        n += 1
        lab[y0, x0] = n
        q, ys, xs = deque([(y0, x0)]), [], []
        while q:
            y, x = q.popleft()
            ys.append(y); xs.append(x)
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                yy, xx = y + dy, x + dx
                if 0 <= yy < h and 0 <= xx < w and small[yy, xx] and not lab[yy, xx]:
                    lab[yy, xx] = n
                    q.append((yy, xx))
        info[n] = (len(ys), float(np.mean(xs)) * step, float(np.mean(ys)) * step)
    return lab, info


def split_grid(im, cols, rows):
    """切格。伸出格子的手脚跟着身体走，不会被格线切断。"""
    im = cutout(im)
    W, H = im.size
    cw, ch = W / cols, H / rows
    arr = np.asarray(im)
    step = max(2, W // 512)
    lab, info = components(arr[..., 3], step)
    if not info:
        sys.exit("抠图后没有内容，请检查原图背景。")
    biggest = max(v[0] for v in info.values())
    owner = {i: min(rows - 1, int(cy // ch)) * cols + min(cols - 1, int(cx // cw))
             for i, (n, cx, cy) in info.items() if n >= biggest * 0.0015}
    merged = [i for i, v in info.items() if v[0] > biggest * 0.6]
    if len(merged) < cols * rows * 0.7:
        print("  注意：有些格子里的角色连在一起了，请看逐帧图，必要时重新生成。")
    # 每块往外扩一点，把半透明边缘也带上
    frames, pad = [], int(max(cw, ch) * 0.25)
    for cell in range(cols * rows):
        ids = [i for i, o in owner.items() if o == cell]
        m = Image.fromarray((np.isin(lab, ids) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))
        m = m.resize((m.width * step, m.height * step), Image.NEAREST).crop((0, 0, W, H))
        f = im.copy()
        f.putalpha(ImageChops.multiply(im.getchannel("A"), m))
        x, y = (cell % cols) * cw, (cell // cols) * ch
        frames.append(f.crop((round(x - pad), round(y - pad), round(x + cw + pad), round(y + ch + pad))))
    return frames


def video_frames(path, count, start=None, end=None):
    """抽帧，并自动找首尾最接近的一段，让循环接得上。"""
    if not shutil.which("ffmpeg"):
        sys.exit("视频路线需要 ffmpeg，请先安装。")
    fps = 12
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf",
                        f"fps={fps},scale='min(720,iw)':-2", f"{t}/%04d.png"], check=True)
        ims = [Image.open(p).convert("RGB") for p in sorted(Path(t).glob("*.png"))]
    if len(ims) < 8:
        sys.exit("视频太短。")
    if start is not None:
        s, e = int(start * fps), min(len(ims) - 1, int((end or 99) * fps))
    else:
        th = np.stack([np.asarray(i.resize((48, 48))).astype(np.float32) for i in ims])
        best, s, e = 1e9, 0, len(ims) - 1
        for i in range(len(ims)):
            for j in range(i + int(fps * 1.2), min(len(ims), i + int(fps * 2.8))):
                move = np.abs(th[i:j] - th[i]).mean((1, 2, 3)).max()
                score = np.abs(th[i] - th[j]).mean() / (move + 1)
                if score < best:
                    best, s, e = score, i, j
        print(f"  循环段 {s / fps:.2f}–{e / fps:.2f} 秒")
    pick = np.linspace(s, e, count, endpoint=False).round().astype(int)
    return [cutout(ims[i]) for i in pick], (e - s) / fps * 1000 / count


# ---------- 排版 ----------
def solid_box(f):
    return f.getchannel("A").point(lambda v: 255 if v > 90 else 0).getbbox()


def align(frames, anchor):
    boxes = [solid_box(f) for f in frames]
    if None in boxes:
        sys.exit(f"第 {boxes.index(None) + 1} 帧是空的，请用 order 跳过或重新生成。")
    if anchor == "cell":
        return frames
    out = []
    for f, (l, t, r, b) in zip(frames, boxes):
        a = np.asarray(f.getchannel("A")).astype(np.float32)
        band = a[int(b - (b - t) * 0.25):b].sum(0)      # 用下半身定左右，挥手不会带偏
        cx = float((band * np.arange(len(band))).sum() / band.sum())
        c = Image.new("RGBA", (f.width * 2, f.height * 2))
        c.paste(f, (round(f.width - cx), round(f.height * 1.6 - b)))
        out.append(c)
    return out


def find_font(cfg):
    for p in [cfg.get("font")] + FONTS:
        if p and Path(p).expanduser().exists():
            return str(Path(p).expanduser())
    sys.exit("找不到可商用中文字体，请在 stickers.json 的 font 里填思源黑体等字体的路径。")


def caption_layer(text, font_path, scale, color="#1d1d1f"):
    S = SIZE * scale
    size = 46
    while size > 18:
        font = ImageFont.truetype(font_path, size * scale)
        l, t, r, b = font.getbbox(text)
        if r - l <= (SIZE - 22) * scale:
            break
        size -= 2
    layer = Image.new("RGBA", (S, S))
    x, y = (S - (r - l)) / 2 - l, S - 7 * scale - (b - t) - t
    ImageDraw.Draw(layer).text((x, y), text, font=font, fill=color, stroke_width=5 * scale, stroke_fill="white")
    return layer, (b - t) / scale + 7


def compose(frames, s, cfg):
    scale = 3
    S = SIZE * scale
    outline = int(s.get("outline", cfg.get("outline", 5)))
    boxes = [solid_box(f) for f in frames]
    L, T = min(b[0] for b in boxes), min(b[1] for b in boxes)
    R, B = max(b[2] for b in boxes), max(b[3] for b in boxes)
    text, cap, cap_h = s.get("text", ""), None, 0
    if text:
        cap, cap_h = caption_layer(text, find_font(cfg), scale, s.get("color", cfg.get("color", "#1d1d1f")))
    m = outline + 3
    # 字压住脚下一点，角色能画得更大
    room_h = SIZE - 2 * m - max(0, cap_h - 8)
    k = min((SIZE - 2 * m) / (R - L), room_h / (B - T)) * scale
    done = []
    for f in frames:
        c = f.crop((L, T, R, B)).resize((max(1, round((R - L) * k)), max(1, round((B - T) * k))), Image.LANCZOS)
        base = Image.new("RGBA", (S, S))
        base.alpha_composite(c, ((S - c.width) // 2, round((m + room_h) * scale) - c.height))
        if outline:
            a = base.getchannel("A").point(lambda v: 255 if v > 110 else 0)
            a = a.filter(ImageFilter.GaussianBlur(outline * scale / 2)).point(lambda v: 255 if v > 14 else 0)
            white = Image.new("RGBA", (S, S), "white")
            white.putalpha(a.filter(ImageFilter.GaussianBlur(scale / 2)))
            base = Image.alpha_composite(white, base)
        if cap:
            base = Image.alpha_composite(base, cap)
        done.append(base.resize((SIZE, SIZE), Image.LANCZOS))
    return done


# ---------- GIF ----------
def save_gif(frames, durations, path, limit=490 * 1024):
    """全部帧共用一套颜色，避免闪色；超限时逐级减色。"""
    flat, masks = [], []
    for f in frames:
        bg = Image.new("RGBA", f.size, "white")
        flat.append(Image.alpha_composite(bg, f).convert("RGB"))
        masks.append(f.getchannel("A").point(lambda v: 255 if v < 128 else 0))
    sheet = Image.new("RGB", (SIZE * len(flat), SIZE))
    for i, f in enumerate(flat):
        sheet.paste(f, (i * SIZE, 0))
    for colors in (255, 192, 128, 96, 64):
        pal = sheet.quantize(colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        plist = (pal.getpalette() or [])[:colors * 3]
        plist += [0] * (765 - len(plist)) + [0, 255, 0]
        out = []
        for f, mk in zip(flat, masks):
            q = f.quantize(palette=pal, dither=Image.Dither.NONE)
            q.putpalette(plist)
            q.paste(255, mask=mk)
            out.append(q)
        out[0].save(path, save_all=True, append_images=out[1:], duration=durations, loop=0,
                    transparency=255, disposal=2, optimize=False)
        if path.stat().st_size <= limit:
            break


def contact(frames, path):
    n = len(frames)
    im = Image.new("RGB", (SIZE * n, SIZE * 2), "#ededed")
    im.paste("#191919", (0, SIZE, SIZE * n, SIZE * 2))
    for i, f in enumerate(frames):
        im.paste(f, (i * SIZE, 0), f)
        im.paste(f, (i * SIZE, SIZE), f)
    im.save(path)


def build(work, only=None):
    cfg = json.loads((work / "stickers.json").read_text("utf-8"))
    out = work / "out"
    (out / "gif").mkdir(parents=True, exist_ok=True)
    (out / "frames").mkdir(exist_ok=True)
    for s in cfg["stickers"]:
        if only and s["id"] not in only:
            continue
        src = work / s["source"]
        if not src.exists():
            print(f"{s['id']} 跳过：还没有 {s['source']}")
            continue
        print(f"{s['id']} {s.get('text', '')}")
        dur = s.get("duration")
        if src.suffix.lower() in (".mp4", ".mov", ".webm"):
            frames, auto = video_frames(src, int(s.get("frames", 16)), s.get("start"), s.get("end"))
            dur = dur or max(60, round(auto / 10) * 10)
            anchor = s.get("anchor", "cell")
        else:
            c, r = map(int, s.get("grid", "3x3").split("x"))
            frames = split_grid(Image.open(src), c, r)
            anchor = s.get("anchor", "bottom")
        if s.get("order"):
            frames = [frames[i - 1] for i in s["order"]]
        frames = compose(align(frames, anchor), s, cfg)
        dur = list(dur) if isinstance(dur, list) else [dur or 110] * len(frames)
        if len(dur) != len(frames):
            sys.exit(f"{s['id']} 的 duration 有 {len(dur)} 个，画面有 {len(frames)} 帧，数量要一致。")
        if s.get("pingpong"):
            frames, dur = frames + frames[-2:0:-1], dur + dur[-2:0:-1]
        contact(frames, out / "frames" / f"{s['id']}.png")
        save_gif(frames, dur, out / "gif" / f"{s['id']}.gif")
    preview(work, cfg)
    qa(work)


def preview(work, cfg):
    cards = ""
    for s in cfg["stickers"]:
        if (work / "out/gif" / f"{s['id']}.gif").exists():
            t = html.escape(s.get("text") or s.get("meaning", ""))
            v = int((work / "out/gif" / f"{s['id']}.gif").stat().st_mtime)
            cards += f'<figure><img src="gif/{s["id"]}.gif?{v}" alt="{t}"><figcaption>{s["id"]} {t}</figcaption></figure>'
    extra = ""
    for name in ("横幅.jpg", "封面.png", "聊天图标.png"):
        p = work / "out" / name
        if p.exists():
            extra += f'<figure><img src="{name}?{int(p.stat().st_mtime)}" alt="{p.stem}"><figcaption>{p.stem}</figcaption></figure>'
    if extra:
        extra = f'<section class="l"><h2>横幅、封面、聊天图标</h2><div class="g">{extra}</div></section>'
    page = f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>{html.escape(cfg.get('name', '表情包'))}</title><style>
body{{margin:0;font:15px -apple-system,"PingFang SC","Microsoft YaHei",sans-serif}}
section{{padding:32px 40px}}h2{{margin:0 0 20px;font-size:17px;font-weight:600}}
.g{{display:flex;flex-wrap:wrap;gap:28px}}figure{{margin:0;text-align:center}}figcaption{{margin-top:8px;opacity:.6}}
.l{{background:#ededed;color:#111}}.d{{background:#191919;color:#eee}}.s img{{width:120px}}</style>
<section class="l"><h2>浅色聊天背景</h2><div class="g">{cards}</div></section>
<section class="d"><h2>深色聊天背景</h2><div class="g">{cards}</div></section>
<section class="l s"><h2>聊天里的实际大小</h2><div class="g">{cards}</div></section>{extra}</html>"""
    (work / "out/preview.html").write_text(page, "utf-8")


# ---------- 投稿图 ----------
def fit_png(im, size, margin):
    im = im.crop(solid_box(im))
    k = min((size - 2 * margin) / im.width, (size - 2 * margin) / im.height)
    im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    c = Image.new("RGBA", (size, size))
    c.alpha_composite(im, ((size - im.width) // 2, (size - im.height) // 2))
    return c


def assets(work, cover, banner, icon, head):
    out = work / "out"
    out.mkdir(exist_ok=True)
    if cover:
        cut = cutout(Image.open(work / cover))
        fit_png(cut, 240, 6).save(out / "封面.png", optimize=True)
        if not icon:   # 没有单独的头像图时，取封面角色最上面一段
            l, t, r, b = solid_box(cut)
            hd = cut.crop((l, t, r, round(t + (b - t) * head)))
            fit_png(hd, 50, 1).save(out / "聊天图标.png", optimize=True)
    if icon:
        fit_png(cutout(Image.open(work / icon)), 50, 1).save(out / "聊天图标.png", optimize=True)
    if banner:
        im = Image.open(work / banner).convert("RGB")
        k = max(750 / im.width, 400 / im.height)
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        x, y = (im.width - 750) // 2, (im.height - 400) // 2
        im = im.crop((x, y, x + 750, y + 400))
        for q in (95, 90, 85, 78, 70):
            im.save(out / "横幅.jpg", quality=q, subsampling=0)
            if (out / "横幅.jpg").stat().st_size <= 490 * 1024:
                break
    preview(work, json.loads((work / "stickers.json").read_text("utf-8")))
    qa(work)


def qa(work):
    cfg = json.loads((work / "stickers.json").read_text("utf-8"))
    bad, seen, n = [], set(), 0
    for s in cfg["stickers"]:
        p = work / "out/gif" / f"{s['id']}.gif"
        if not p.exists():
            continue
        n += 1
        im, kb = Image.open(p), p.stat().st_size / 1024
        fr = [np.asarray((im.seek(i), im.convert("RGBA"))[1]).astype(np.int16) for i in range(im.n_frames)]
        ms = im.info.get("duration", 0)
        move = max(np.abs(f - fr[0]).mean() for f in fr)
        touch = any(f[[0, -1], :, 3].any() or f[:, [0, -1], 3].any() for f in fr)
        errs = []
        if im.size != (SIZE, SIZE): errs.append(f"尺寸 {im.size}")
        if kb > 500: errs.append("超过 500KB")
        if im.n_frames < 2: errs.append("没有动起来")
        if im.info.get("loop") != 0: errs.append("不循环")
        if move < 4: errs.append("动作太小")
        if touch: errs.append("碰到画面边缘")
        mean = s.get("meaning", "")
        if not 1 <= len(mean) <= 4: errs.append("含义词要 1 到 4 个字")
        if mean in seen: errs.append("含义词重复")
        seen.add(mean)
        print(f"  {s['id']}  {im.n_frames} 帧  末帧 {ms}ms  {kb:.0f}KB  {'；'.join(errs) or '通过'}")
        bad += errs
    for name, size, lim in (("封面.png", (240, 240), 500), ("聊天图标.png", (50, 50), 100), ("横幅.jpg", (750, 400), 500)):
        p = work / "out" / name
        if p.exists():
            ok = Image.open(p).size == size and p.stat().st_size <= lim * 1024
            print(f"  {name}  {'通过' if ok else '不合格'}")
            bad += [] if ok else [name]
        else:
            print(f"  {name}  还没做")
    if n < 8:
        print(f"  目前 {n} 个，整套至少要 8 个（只交单品可忽略）")
    print("规格检查通过，画面还要自己看一遍。" if not bad else f"有 {len(bad)} 处要改。")
    return not bad


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    b = sub.add_parser("build"); b.add_argument("work", type=Path); b.add_argument("--only", nargs="+")
    a = sub.add_parser("assets"); a.add_argument("work", type=Path)
    for k in ("cover", "banner", "icon"):
        a.add_argument("--" + k)
    a.add_argument("--head", type=float, default=0.5, help="头部占封面角色高度的比例")
    q = sub.add_parser("qa"); q.add_argument("work", type=Path)
    x = ap.parse_args()
    if x.cmd == "check":
        print("Pillow、numpy 已就绪；ffmpeg", "已就绪" if shutil.which("ffmpeg") else "没有（只影响视频路线）")
        print("字体：", next((p for p in FONTS if Path(p).expanduser().exists()), "没找到思源黑体，请在 stickers.json 里指定"))
    elif x.cmd == "build":
        build(x.work, x.only)
    elif x.cmd == "assets":
        assets(x.work, x.cover, x.banner, x.icon, x.head)
    else:
        sys.exit(0 if qa(x.work) else 1)


if __name__ == "__main__":
    main()
