import json
import os
import re
import shutil
import subprocess
from pathlib import Path

# =========================
# DutchTube MP4 多视频版
# YouTube -> video.mp4 -> Whisper字幕 -> 重点词 -> learning_video.mp4
# =========================

BASE = Path(__file__).parent
VIDEOS = BASE / "videos"
VIDEOS.mkdir(exist_ok=True)

MODEL = "base"   # 想更快用 "tiny"，想更准用 "small"
SUBTITLE_DELAY = 0.8  # 字幕整体延后秒数；如果字幕还是太快，改成 1.2；如果太慢，改成 0.3

# 你可以慢慢往这里加 NT2 高频词/词组
VOCAB = {
    # phrases
    "rekening houden met": "take into account",
    "in de gaten houden": "keep an eye on",
    "met name": "especially",
    "op het gebied van": "in the field of",
    "ten opzichte van": "compared with",
    "afhankelijk van": "depending on",
    "aan de hand van": "based on / using",
    "tot zijn beschikking": "at one's disposal",
    "van toepassing": "applicable",
    "te maken hebben met": "to have to do with",
    "er sprake van": "there is / there are",
    "in aanmerking komen": "to be eligible",
    "ter beschikking stellen": "to make available",
    "op de hoogte zijn": "to be aware / informed",
    "het gevolg van": "the result of",
    "een rol spelen": "to play a role",

    # words
    "verstandig": "sensible / wise",
    "keuze": "choice",
    "garantie": "warranty",
    "onderhoud": "maintenance",
    "trekkracht": "pulling power",
    "terugschakelen": "to shift down",
    "schakelen": "to shift gears",
    "versnelling": "gear",
    "dealer": "dealer",
    "proefrit": "test drive",
    "voertuig": "vehicle",
    "benzine": "petrol",
    "hybride": "hybrid",
    "verzekering": "insurance",
    "belasting": "tax",
    "werkgever": "employer",
    "werknemer": "employee",
    "inkomen": "income",
    "uitkering": "benefit / allowance",
    "gemeente": "municipality",
    "overheid": "government",
    "aanvraag": "application / request",
    "afspraak": "appointment",
    "duurzaam": "sustainable",
    "ontwikkeling": "development",
    "onderzoek": "research",
    "maatregel": "measure",
    "veiligheid": "safety",
    "gezondheid": "health",
    "omgeving": "environment / surroundings",
    "mogelijk": "possible",
    "waarschijnlijk": "probably / likely",
    "gemiddeld": "average",
    "verschil": "difference",
    "voordeel": "advantage",
    "nadeel": "disadvantage",
}


def safe_name(name: str) -> str:
    name = re.sub(r'[\\/:*?"<>|]', "_", name).strip()
    return name or "Untitled"


def unique_folder(title: str) -> Path:
    title = safe_name(title)
    folder = VIDEOS / title
    if not folder.exists():
        return folder

    i = 2
    while True:
        candidate = VIDEOS / f"{title} ({i})"
        if not candidate.exists():
            return candidate
        i += 1


def run(cmd, cwd=None):
    print("\n>>> " + " ".join(map(str, cmd)))
    subprocess.run(cmd, check=True, cwd=cwd)


def check_ffmpeg():
    if shutil.which("ffmpeg") is None:
        print("找不到 ffmpeg。请先安装 FFmpeg，并确认 ffmpeg -version 能运行。")
        raise SystemExit


def download_video(url: str, folder: Path):
    print("\n开始下载 YouTube 视频...")
    run([
        "python", "-m", "yt_dlp",
        "--no-playlist",
        "-f", "best[ext=mp4]/best",
        "-o", str(folder / "video.mp4"),
        url
    ])


def transcribe_video(folder: Path):
    print("\nWhisper 正在生成字幕。CPU 会慢一点，别关窗口...")
    import whisper

    model = whisper.load_model(MODEL)
    result = model.transcribe(str(folder / "video.mp4"), language="nl", fp16=False)

    segments = []
    for seg in result.get("segments", []):
        text = seg.get("text", "").strip()
        if text:
            segments.append({
                "start": float(seg["start"]),
                "end": float(seg["end"]),
                "text": text
            })

    (folder / "transcript.json").write_text(
        json.dumps(segments, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    make_transcript_txt(folder, segments)

    print(f"字幕完成：{len(segments)} 句")
    return segments


def make_transcript_txt(folder: Path, segments):
    txt_path = folder / "transcript.txt"

    lines = []
    for seg in segments:
        start = int(seg["start"])
        h = start // 3600
        m = (start % 3600) // 60
        s = start % 60

        if h > 0:
            time_str = f"[{h:02d}:{m:02d}:{s:02d}]"
        else:
            time_str = f"[{m:02d}:{s:02d}]"

        lines.append(f"{time_str} {seg['text']}")

    txt_path.write_text("\n\n".join(lines), encoding="utf-8")
    print("已生成 transcript.txt")

def load_segments(folder: Path):
    p = folder / "transcript.json"
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def ass_time(seconds: float) -> str:
    # ASS format: H:MM:SS.CS
    cs = int(round((seconds - int(seconds)) * 100))
    total = int(seconds)
    h = total // 3600
    m = (total % 3600) // 60
    s = total % 60
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def ass_escape(text: str) -> str:
    text = text.replace("\\", "\\\\")
    text = text.replace("{", "\\{").replace("}", "\\}")
    text = text.replace("\n", "\\N")
    return text


def wrap_text(text: str, max_len: int = 42) -> str:
    words = text.split()
    lines, line = [], ""
    for w in words:
        if len(line) + len(w) + 1 <= max_len:
            line = (line + " " + w).strip()
        else:
            if line:
                lines.append(line)
            line = w
    if line:
        lines.append(line)
    return "\\N".join(lines[:2])  # 字幕最多两行


def find_vocab(text: str, max_items: int = 3):
    lower = text.lower()
    found = []

    # phrase first: longer expressions first
    for key in sorted(VOCAB.keys(), key=len, reverse=True):
        if key.lower() in lower:
            found.append((key, VOCAB[key]))

    # remove duplicates
    unique = []
    seen = set()
    for k, v in found:
        if k not in seen:
            unique.append((k, v))
            seen.add(k)

    return unique[:max_items]


def make_ass(folder: Path, segments):
    ass_path = folder / "subtitle_vocab.ass"

    header = r"""[Script Info]
ScriptType: v4.00+
ScaledBorderAndShadow: yes
PlayResX: 1280
PlayResY: 720

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,Arial,44,&H00FFFFFF,&H000000FF,&H00000000,&H99000000,0,0,0,0,100,100,0,0,1,3,1,2,50,50,95,1
Style: Vocab,Arial,31,&H0000FFFF,&H000000FF,&H00000000,&H99000000,0,0,0,0,100,100,0,0,1,2,1,2,50,50,35,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    lines = [header]

    for seg in segments:
        start_sec = max(0, seg["start"] + SUBTITLE_DELAY)
        end_sec = max(start_sec + 0.25, seg["end"] + SUBTITLE_DELAY)
        start = ass_time(start_sec)
        end = ass_time(end_sec)
        text = ass_escape(wrap_text(seg["text"]))

        lines.append(f"Dialogue: 0,{start},{end},Main,,0,0,0,,{text}\n")

        vocab_items = find_vocab(seg["text"])
        if vocab_items:
            vocab_lines = []
            for k, v in vocab_items:
                vocab_lines.append(f"{k} → {v}")
            vocab_text = ass_escape("\\N".join(vocab_lines))
            lines.append(f"Dialogue: 1,{start},{end},Vocab,,0,0,0,,{vocab_text}\n")

    ass_path.write_text("".join(lines), encoding="utf-8-sig")
    return ass_path


def render_learning_video(folder: Path):
    check_ffmpeg()

    segments = load_segments(folder)
    if not segments:
        print("找不到 transcript.json，不能生成学习视频。")
        return

    make_ass(folder, segments)

    output = folder / "learning_video.mp4"
    if output.exists():
        output.unlink()

    print("\nFFmpeg 正在生成 learning_video.mp4...")

    # 在 folder 里运行，避免 Windows 路径在 ffmpeg filter 里出错
    run([
        "ffmpeg",
        "-y",
        "-i", "video.mp4",
        "-vf", "ass=subtitle_vocab.ass",
        "-c:a", "copy",
        "learning_video.mp4"
    ], cwd=folder)

    print("\n完成：")
    print(output)


def open_folder(folder: Path):
    try:
        os.startfile(folder)
    except Exception:
        print(folder)


def add_video():
    title = input("给这个视频起个名字，例如 NT2 2024 deel 2：\n> ").strip()
    folder = unique_folder(title)
    folder.mkdir(parents=True, exist_ok=True)

    url = input("粘贴 YouTube 链接：\n> ").strip()

    try:
        download_video(url, folder)
        transcribe_video(folder)
        render_learning_video(folder)
        open_folder(folder)
    except Exception as e:
        print("\n出错了：")
        print(e)
        print("\n这个视频文件夹保留在：")
        print(folder)


def list_video_folders():
    return sorted([p for p in VIDEOS.iterdir() if p.is_dir()], key=lambda x: x.name.lower())


def choose_video():
    items = list_video_folders()
    if not items:
        print("还没有视频。先选 1 新增视频。")
        return None

    print("\n已有视频：")
    for i, p in enumerate(items, 1):
        marker = " ✅" if (p / "learning_video.mp4").exists() else ""
        print(f"{i}. {p.name}{marker}")

    choice = input("\n输入编号：").strip()
    if not choice.isdigit():
        print("请输入数字。")
        return None

    idx = int(choice) - 1
    if idx < 0 or idx >= len(items):
        print("编号不对。")
        return None

    return items[idx]


def open_existing():
    folder = choose_video()
    if folder:
        open_folder(folder)
        mp4 = folder / "learning_video.mp4"
        if mp4.exists():
            print("\n学习视频在这里：")
            print(mp4)
        else:
            print("\n这个文件夹里还没有 learning_video.mp4。可以选 3 重新生成。")


def regenerate_existing():
    folder = choose_video()
    if not folder:
        return

    if not (folder / "video.mp4").exists():
        print("这个文件夹里没有 video.mp4，不能重新生成。")
        return

    if not (folder / "transcript.json").exists():
        print("没有 transcript.json，先重新 Whisper 转字幕...")
        transcribe_video(folder)

    segments = load_segments(folder)
    if segments and not (folder / "transcript.txt").exists():
        make_transcript_txt(folder, segments)

    render_learning_video(folder)
    open_folder(folder)


def delete_video():
    folder = choose_video()
    if not folder:
        return

    confirm = input(f"确定删除 {folder.name} 吗？输入 yes 确认：").strip().lower()
    if confirm == "yes":
        shutil.rmtree(folder)
        print("已删除。")
    else:
        print("取消删除。")


def main():
    while True:
        print("\n==============================")
        print(" DutchTube MP4 学习版")
        print("==============================")
        print("1. 新增视频")
        print("2. 打开已有视频文件夹")
        print("3. 重新生成学习视频")
        print("4. 删除视频")
        print("5. 退出")

        choice = input("请选择：").strip()

        if choice == "1":
            add_video()
        elif choice == "2":
            open_existing()
        elif choice == "3":
            regenerate_existing()
        elif choice == "4":
            delete_video()
        elif choice == "5":
            break
        else:
            print("输入错了。")


if __name__ == "__main__":
    main()
