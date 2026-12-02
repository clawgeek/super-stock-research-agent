#!/usr/bin/env python3
"""把截图 + TTS 旁白合成为演示视频：1920x1080，按句对齐画面与字幕。"""
import os, re, subprocess, json, math

BASE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(BASE, "assets")
AUDIO = os.path.join(BASE, "audio")
SLIDES = os.path.join(BASE, "slides")
OUT = os.path.join(BASE, "vibe-research-demo.mp4")
os.makedirs(SLIDES, exist_ok=True)

W, H = 1920, 1080
IMG_H = 896

def _find_font(candidates):
    for p in candidates:
        if os.path.exists(p):
            return p
    return candidates[-1]

FONT_REG = _find_font([
    "/opt/vm/preinstall/npm-global/lib/node_modules/@larksuite/whiteboard-cli/dist/fonts/NotoSansSC-Regular.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "NotoSansCJK-Regular.ttc",
])
FONT_BOLD = _find_font([
    "/opt/vm/preinstall/npm-global/lib/node_modules/@larksuite/whiteboard-cli/dist/fonts/NotoSansSC-Bold.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "NotoSansCJK-Bold.ttc",
])

# (segment, 图片, 字幕)
SCRIPT = [
    ("A", "home.png", "大家好，今天带你认识一款开源的个人 AI 投研工作台，Vibe-Research。它把行情、研报、估值、财务、公告、资金面和资讯都配齐，装进一个跑在你自己电脑上的工作台。"),
    ("A", "home.png", "先说清楚：它不替你做买卖决定，也不荐股、不预测涨跌；数据和事实由它整理，分析方向交给你自己接入的 AI。"),
    ("A", "home.png", "打开首页就是一个对话窗口，日常可以先在这里梳理思路。左上角这个 Agent 开关默认是关的；需要联网查证、多步研究的时候，再把它打开。"),
    ("A", "daily-review.png", "进「每日复盘」，大盘指数、全球市场隔夜表现、短线情绪、成交额排行和板块资金，一屏就能看全。"),
    ("A", "daily-review.png", "看完盘面，你可以把这一页的客观数据交给本地模型，让它帮你做一份当日复盘。"),
    ("B", "intel.png", "「资讯雷达」汇总了十二个赛道、上百个公开资讯源，还有公开新闻和 A 股公告，帮你从一堆线索里找出值得进一步核对的信息。"),
    ("B", "sectors.png", "「产业信号」跟踪上下游的产业数据和招聘等信号；「板块中心」按板块和产业链环节，帮你梳理方向和相关公司。"),
    ("B", "research.png", "到「个股研究」，选一家 A 股公司，研究会按六个阶段一步步展开：公司画像、财务、盈利预期、估值、风险，最后形成报告。"),
    ("B", "research.png", "每个数字都会保留证据来源、计算依据和资料期；遇到来源冲突或者缺数据，会如实记下来，不把空缺当成零。"),
    ("B", "debate.png", "有不同看法，可以用「多空辩论」让正反两方围绕同一份资料交锋；想验证一条规则，就用「回测」结合历史数据检查表现。"),
    ("C", "watchlist.png", "「自选股」可以批量粘贴代码，一屏看现价、涨跌、估值和换手；「我的持仓」整理自己的台账，只存在本地。"),
    ("C", "my-reports.png", "自己的研报可以拖进「我的研报」，支持 PDF、Word、表格和文本；围绕资料提问时，引用可以回到原文核对。"),
    ("C", "notes.png", "复盘、要点和研究结论都会沉淀在「研究记录」里，方便以后回看、比较和继续积累。"),
    ("C", "settings.png", "最后是接入 AI：可以用本机已登录的 Codex、Claude Code 或 WorkBuddy 订阅，也可以填自己的模型 API，比如 DeepSeek、MiMo、OpenAI 这些兼容端点。"),
    ("C", "settings.png", "你的持仓、研报和 API key 都只保存在本机，不上传、不进仓库；本机接口也只监听回环地址。"),
    ("C", "home.png", "这是一个 MIT 开源项目，源码就在仓库里，欢迎拿去改成适合自己的投研助手。祝你研究顺利；投资有风险，决策请独立判断。"),
]

SEG_AUDIO = {"A": "seg1.wav", "B": "seg2.wav", "C": "seg3.wav"}


def probe_duration(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", path], capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def chars(s):
    return len(re.findall(r"[\w一-鿿]", s))


def wrap(text, n=26):
    lines, cur = [], ""
    for ch in text:
        cur += ch
        if len(cur) >= n and ch in "，。；：、」）":
            lines.append(cur); cur = ""
    if cur:
        lines.append(cur)
    return lines[:3]


def build_slides():
    from PIL import Image, ImageDraw, ImageFont
    seg_dur = {k: probe_duration(os.path.join(AUDIO, v)) for k, v in SEG_AUDIO.items()}
    # 每段句长权重
    by_seg = {}
    for i, (seg, img, text) in enumerate(SCRIPT):
        by_seg.setdefault(seg, []).append(i)
    durations = [0.0] * len(SCRIPT)
    for seg, idxs in by_seg.items():
        weights = [chars(SCRIPT[i][2]) for i in idxs]
        total = sum(weights)
        for i, w in zip(idxs, weights):
            durations[i] = seg_dur[seg] * w / total

    slides_meta = []
    for i, (seg, img, text) in enumerate(SCRIPT):
        canvas = Image.new("RGB", (W, H), (15, 17, 21))
        im = Image.open(os.path.join(ASSETS, img)).convert("RGB")
        scale = IMG_H / im.height
        im = im.resize((int(im.width * scale), IMG_H))
        x = (W - im.width) // 2
        canvas.paste(im, (x, 0))
        d = ImageDraw.Draw(canvas)
        d.rectangle([x, 0, x + im.width, IMG_H], outline=(42, 48, 64), width=2)
        # 字幕
        f = ImageFont.truetype(FONT_REG, 32)
        lines = wrap(text)
        line_h = 44
        y0 = IMG_H + (H - IMG_H - line_h * len(lines)) // 2
        for ln in lines:
            tw = d.textlength(ln, font=f)
            d.text(((W - tw) // 2 + 2, y0 + 2), ln, font=f, fill=(0, 0, 0))
            d.text(((W - tw) // 2, y0), ln, font=f, fill=(245, 247, 250))
            y0 += line_h
        slide_path = os.path.join(SLIDES, f"slide_{i:02d}.png")
        canvas.save(slide_path)
        slides_meta.append({"path": slide_path, "duration": durations[i]})
    return slides_meta, seg_dur


def main():
    slides_meta, seg_dur = build_slides()
    total = sum(m["duration"] for m in slides_meta)
    print("seg durations:", {k: round(v, 2) for k, v in seg_dur.items()})
    print("total video: %.1fs" % total)

    # 每段幻灯片编码为纯视频临时 mp4（不带静音音轨，避免合流时被误选为音轨）
    clips = []
    for i, m in enumerate(slides_meta):
        clip = os.path.join(SLIDES, f"clip_{i:02d}.mp4")
        subprocess.run([
            "ffmpeg", "-y", "-loglevel", "error",
            "-loop", "1", "-t", f"{m['duration']:.3f}", "-i", m["path"],
            "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-pix_fmt", "yuv420p", "-r", "24", "-an", clip], check=True)
        clips.append(clip)

    # 拼接清单
    concat_list = os.path.join(SLIDES, "concat.txt")
    with open(concat_list, "w") as f:
        for c in clips:
            f.write(f"file '{c}'\n")

    # 旁白拼接
    audio_list = os.path.join(AUDIO, "concat.txt")
    with open(audio_list, "w") as f:
        for w in SEG_AUDIO.values():
            f.write(f"file '{os.path.join(AUDIO, w)}'\n")

    silent_video = os.path.join(SLIDES, "silent.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat",
                    "-safe", "0", "-i", concat_list, "-c", "copy", silent_video], check=True)

    # 旁白先拼成一条标准 WAV，避免多 WAV 直接入流时格式不一致
    narration = os.path.join(AUDIO, "narration.wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat",
                    "-safe", "0", "-i", audio_list, "-c:a", "pcm_s16le",
                    "-ar", "44100", "-ac", "2", narration], check=True)

    # 显式映射：视频来自幻灯片拼接，音频来自旁白
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-i", silent_video, "-i", narration,
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
        "-shortest", OUT], check=True)
    print("saved", OUT)


if __name__ == "__main__":
    main()
