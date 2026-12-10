"""Build the vertical poll video with a natural English voiceover."""
import asyncio, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
FF = r"C:\Users\pingguye\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0-full_build\bin\ffmpeg.exe"
FP = r"C:\Users\pingguye\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0-full_build\bin\ffprobe.exe"

VOICE = os.environ.get("VOICE", "en-US-AvaMultilingualNeural")
RATE = "-2%"

LINES = {
    1: "We built a tool that predicts how your project will die. Then we ran it on itself.",
    2: "Twenty-eight percent. It dies in month seven. And the cause isn't money. It's that nobody needs it. Thirty-seven percent of all runs.",
    3: "A chart is not a decision. So we stopped selling a dashboard, and started selling ninety minutes with a human.",
    4: "Now the honest question. A: someone will actually pay for this. B: nobody needs it. It's just fun to click.",
    5: "Vote A or B. Then go run it on your own project. It's free.",
}


async def synth():
    import edge_tts
    for i, text in LINES.items():
        out = os.path.join(HERE, f"vo{i}.mp3")
        comm = edge_tts.Communicate(text, VOICE, rate=RATE)
        await comm.save(out)
        print("tts", i, os.path.getsize(out))


def dur(path):
    r = subprocess.run([FP, "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=noprint_wrappers=1:nokey=1", path],
                       capture_output=True, text=True)
    return float(r.stdout.strip())


def build():
    segs = []
    for i in range(1, 6):
        a = dur(os.path.join(HERE, f"vo{i}.mp3"))
        d = max(3.6, a + 0.95)
        seg = os.path.join(HERE, f"seg_vo{i}.mp4")
        cmd = [
            FF, "-hide_banner", "-loglevel", "error", "-y",
            "-loop", "1", "-t", f"{d:.3f}", "-i", os.path.join(HERE, f"v{i}.png"),
            "-i", os.path.join(HERE, f"vo{i}.mp3"),
            "-filter_complex",
            f"[0:v]fps=30,scale=1080:1920,fade=t=in:st=0:d=0.35,format=yuv420p[v];"
            f"[1:a]apad=whole_dur={d:.3f},aformat=sample_rates=44100:channel_layouts=stereo[a]",
            "-map", "[v]", "-map", "[a]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "19",
            "-c:a", "aac", "-b:a", "128k", "-t", f"{d:.3f}", seg,
        ]
        subprocess.run(cmd, check=True)
        segs.append(seg)
        print(f"seg {i}: audio {a:.2f}s -> {d:.2f}s")

    lst = os.path.join(HERE, "vo_list.txt")
    with open(lst, "w", encoding="utf-8") as f:
        for s in segs:
            f.write(f"file '{os.path.basename(s)}'\n")

    out = os.path.join(HERE, "deadlab_vote_vo.mp4")
    subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "concat", "-safe", "0", "-i", lst,
                    "-c", "copy", "-movflags", "+faststart", out], check=True)
    print("out", out, os.path.getsize(out), "dur", round(dur(out), 2))
    for s in segs:
        os.remove(s)
    os.remove(lst)


if __name__ == "__main__":
    asyncio.run(synth())
    build()
