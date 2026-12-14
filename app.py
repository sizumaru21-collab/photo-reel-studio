import io
import os
import math
import tempfile
import subprocess
from pathlib import Path

import streamlit as st
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps
import imageio_ffmpeg

W, H = 1080, 1080
FPS = 30

st.set_page_config(page_title="Photo Reel Studio", page_icon="🎞️", layout="centered")

st.title("🎞️ Photo Reel Studio")
st.write("Upload 10 photos. The app automatically creates a moving photo-reel video in the style of your reference, without music.")

with st.sidebar:
    st.header("Video settings")
    year = st.text_input("Year / headline", value="2026")
    username = st.text_input("Username (optional)", value="@yourusername")
    caption = st.text_input("Main caption", value="This is how I looked")
    duration = st.slider("Video duration (seconds)", min_value=10, max_value=30, value=15)
    format_choice = st.selectbox("Video format", ["Square · 1080 × 1080", "Vertical · 1080 × 1920"])
    add_username = st.checkbox("Show username", value=True)
    add_caption = st.checkbox("Show headline", value=True)

uploads = st.file_uploader(
    "Choose exactly 10 photos",
    type=["jpg", "jpeg", "png", "webp"],
    accept_multiple_files=True,
    help="The order here determines the order in the video."
)

if uploads:
    st.caption(f"{len(uploads)} of 10 photos selected")
    if len(uploads) <= 10:
        cols = st.columns(5)
        for i, f in enumerate(uploads):
            with cols[i % 5]:
                st.image(f, caption=f"Photo {i+1}", use_container_width=True)
    else:
        st.error("Please upload exactly 10 photos.")

def get_font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def cover(img, size, focal=(0.5, 0.5)):
    return ImageOps.fit(img.convert("RGB"), size, method=Image.Resampling.LANCZOS, centering=focal)

def rounded_photo(canvas, photo, box, radius=18, zoom=1.0):
    x, y, bw, bh = box
    iw = max(1, int(bw * zoom))
    ih = max(1, int(bh * zoom))
    p = cover(photo, (iw, ih))
    # Crop zoomed image back to the target card dimensions.
    left = max(0, (iw - bw) // 2)
    top = max(0, (ih - bh) // 2)
    p = p.crop((left, top, left + bw, top + bh))
    shadow = Image.new("RGBA", (bw + 36, bh + 36), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle((14, 14, bw + 20, bh + 20), radius=radius+4, fill=(0, 0, 0, 115))
    shadow = shadow.filter(ImageFilter.GaussianBlur(12))
    canvas.alpha_composite(shadow, (x-18, y-12))
    mask = Image.new("L", (bw, bh), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, bw-1, bh-1), radius=radius, fill=255)
    canvas.paste(p, (x, y), mask)

def make_frame(photos, t, total, headline, year_text, user, show_headline, show_user, out_size):
    ow, oh = out_size
    idx = min(9, int((t / total) * 10))
    local = (t / total * 10) - idx
    next_idx = (idx + 1) % 10
    # Slightly animated full-frame blurred background.
    bg = cover(photos[idx], (ow, oh)).filter(ImageFilter.GaussianBlur(28))
    bg = Image.blend(bg, Image.new("RGB", (ow, oh), (12, 12, 16)), 0.30).convert("RGBA")
    overlay = Image.new("RGBA", (ow, oh), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Layouts echo the reference: floating photo cards over a soft, full-bleed photo.
    layouts = [
        (0.17, 0.16, 0.66, 0.62),
        (0.12, 0.18, 0.57, 0.60),
        (0.30, 0.13, 0.58, 0.62),
        (0.16, 0.19, 0.68, 0.58),
        (0.20, 0.12, 0.61, 0.66),
    ]
    lx, ly, lw, lh = layouts[idx % len(layouts)]
    # Scale layout relative to the output canvas; preserve a tall-photo friendly frame.
    card_w, card_h = int(ow * lw), int(oh * lh)
    x, y = int(ow * lx), int(oh * ly)
    zoom = 1.0 + 0.055 * (0.5 - 0.5 * math.cos(math.pi * local))
    rounded_photo(overlay, photos[idx], (x, y, card_w, card_h), radius=18, zoom=zoom)

    # Secondary floating photo card, changing with the sequence.
    if idx not in (8, 9):
        sw, sh = int(ow * 0.23), int(oh * 0.22)
        sx = int(ow * (0.68 if idx % 2 == 0 else 0.08))
        sy = int(oh * (0.08 if idx % 3 else 0.67))
        rounded_photo(overlay, photos[next_idx], (sx, sy, sw, sh), radius=12, zoom=1.025)

    # Text treatment inspired by the reference.
    if show_headline:
        f = get_font(max(22, int(ow * 0.027)), bold=False)
        text = f"{headline}\nin {year_text}"
        bbox = draw.multiline_textbbox((0, 0), text, font=f, spacing=8, align="center")
        tw = bbox[2] - bbox[0]
        tx = (ow - tw) // 2
        ty = int(oh * 0.77)
        draw.rounded_rectangle((tx-18, ty-12, tx+tw+18, ty+(bbox[3]-bbox[1])+15), radius=8, fill=(0,0,0,48))
        draw.multiline_text((tx, ty), text, font=f, fill=(255,255,255,245), spacing=8, align="center", stroke_width=1, stroke_fill=(0,0,0,100))

    if show_user and user.strip():
        uf = get_font(max(17, int(ow * 0.018)), bold=True)
        label = user.strip()
        draw.text((int(ow*0.73), int(oh*0.87)), "◎", font=get_font(max(28, int(ow*0.035))), fill=(255,255,255,245))
        draw.text((int(ow*0.73), int(oh*0.915)), label, font=uf, fill=(255,255,255,245))

    frame = Image.alpha_composite(bg, overlay).convert("RGB")
    # Last 1.2 seconds: fade to a dark closing frame, retaining the final photo softly.
    remaining = total - t
    if remaining < 1.2:
        amount = max(0.0, min(0.88, (1.2 - remaining) / 1.2 * 0.88))
        frame = Image.blend(frame, Image.new("RGB", frame.size, (5, 5, 8)), amount)
        d = ImageDraw.Draw(frame)
        icon_font = get_font(int(ow * 0.075), bold=True)
        handle_font = get_font(max(20, int(ow * 0.022)), bold=True)
        d.text((ow//2, int(oh*0.43)), "◎", font=icon_font, fill=(255,255,255), anchor="mm")
        if show_user and user.strip():
            d.text((ow//2, int(oh*0.52)), user.strip(), font=handle_font, fill=(255,255,255), anchor="mm")
    return np.asarray(frame, dtype=np.uint8)

def render_video(photos, total, headline, year_text, user, show_headline, show_user, out_size):
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    fd, output_path = tempfile.mkstemp(suffix=".mp4")
    os.close(fd)
    ow, oh = out_size
    cmd = [
        ffmpeg, "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{ow}x{oh}", "-pix_fmt", "rgb24", "-r", str(FPS), "-i", "-",
        "-an", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", output_path
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        count = int(total * FPS)
        for frame_no in range(count):
            t = frame_no / FPS
            frame = make_frame(photos, t, total, headline, year_text, user, show_headline, show_user, out_size)
            proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        stderr = proc.stderr.read().decode("utf-8", errors="replace")
        code = proc.wait()
        if code != 0:
            raise RuntimeError(stderr[-3000:])
    except Exception:
        proc.kill()
        raise
    return output_path

if st.button("✨ Generate my video", type="primary", use_container_width=True):
    if len(uploads) != 10:
        st.error("Upload exactly 10 photos before generating.")
    else:
        try:
            with st.spinner("Creating your video. This may take a few minutes..."):
                photos = []
                for f in uploads:
                    im = Image.open(io.BytesIO(f.getvalue())).convert("RGB")
                    photos.append(im)
                out_size = (1080, 1080) if format_choice.startswith("Square") else (1080, 1920)
                video_path = render_video(
                    photos, duration, caption, year, username,
                    add_caption, add_username, out_size
                )
            video_bytes = Path(video_path).read_bytes()
            st.success("Your video is ready. No music has been added.")
            st.video(video_bytes)
            st.download_button(
                "⬇️ Download MP4 video",
                data=video_bytes,
                file_name="my_photo_reel.mp4",
                mime="video/mp4",
                use_container_width=True
            )
            try:
                os.remove(video_path)
            except OSError:
                pass
        except Exception as e:
            st.error(f"Video generation failed: {e}")
            st.info("Try using JPG photos, or reduce the video duration.")
st.divider()
st.caption("Privacy: photos are processed by the machine/server running this Streamlit app. For private photos, run it locally on a trusted computer. Do not deploy it publicly without adding authentication.")
