
import streamlit as st
import yt_dlp
import subprocess
import tempfile
import os
import glob
import shutil
import json

# =====================================
# PAGE CONFIG
# =====================================

st.set_page_config(
    page_title="Reaction Video Maker",
    page_icon="🎬",
    layout="wide"
)

st.title("🎬 Reaction Video Maker")
st.caption("Create professional reaction videos online")

st.divider()

# =====================================
# HELPER FUNCTIONS
# =====================================

def get_media_info(path):

    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_streams",
        "-of", "json",
        path
    ]

    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        check=True
    )

    data = json.loads(result.stdout)

    streams = data.get("streams", [])

    return {
        "video": any(
            s.get("codec_type") == "video"
            for s in streams
        ),
        "audio": any(
            s.get("codec_type") == "audio"
            for s in streams
        )
    }


def find_downloaded_video(info, ydl, temp_dir):

    candidates = []

    try:
        requested = info.get("requested_downloads", [])

        for item in requested:
            filepath = item.get("filepath")
            if filepath:
                candidates.append(filepath)

    except Exception:
        pass

    try:
        candidates.append(
            ydl.prepare_filename(info)
        )
    except Exception:
        pass

    # Check possible merged extensions
    for path in list(candidates):

        base = os.path.splitext(path)[0]

        candidates.extend([
            base + ".mp4",
            base + ".mkv",
            base + ".webm",
            base + ".mov"
        ])

    for path in candidates:

        if (
            path
            and os.path.isfile(path)
            and os.path.getsize(path) > 0
        ):
            return path

    # Fallback search
    files = glob.glob(
        os.path.join(temp_dir, "youtube.*")
    )

    for path in files:

        if (
            os.path.isfile(path)
            and os.path.getsize(path) > 0
            and not path.endswith((".part", ".ytdl"))
        ):
            return path

    return None


def download_youtube_video(url, temp_dir):

    output_template = os.path.join(
        temp_dir,
        "youtube.%(ext)s"
    )

    ydl_opts = {
        "format": "bv*+ba/b",
        "outtmpl": output_template,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "retries": 5,
        "fragment_retries": 5,
        "socket_timeout": 30,
        "merge_output_format": "mp4"
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:

        info = ydl.extract_info(
            url,
            download=True
        )

        if not info:
            raise Exception(
                "Could not retrieve video information."
            )

        video_path = find_downloaded_video(
            info,
            ydl,
            temp_dir
        )

    if not video_path:
        raise Exception(
            "Downloaded file is missing or empty. "
            "Check YouTube availability and server logs."
        )

    return video_path


def crop_reaction_video(
    input_file,
    output_file,
    width_percent,
    height_percent,
    x_percent,
    y_percent
):

    info = get_media_info(input_file)

    if not info["video"]:
        raise Exception("Reaction video has no video stream.")

    probe = subprocess.run(
        [
            "ffprobe",
            "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=width,height",
            "-of", "json",
            input_file
        ],
        capture_output=True,
        text=True,
        check=True
    )

    dimensions = json.loads(probe.stdout)["streams"][0]

    width = dimensions["width"]
    height = dimensions["height"]

    crop_w = max(2, int(width * width_percent / 100))
    crop_h = max(2, int(height * height_percent / 100))

    # Ensure even dimensions
    crop_w -= crop_w % 2
    crop_h -= crop_h % 2

    crop_x = int(
        (width - crop_w) * x_percent / 100
    )

    crop_y = int(
        (height - crop_h) * y_percent / 100
    )

    crop_x -= crop_x % 2
    crop_y -= crop_y % 2

    command = [
        "ffmpeg",
        "-y",
        "-i", input_file,
        "-vf",
        f"crop={crop_w}:{crop_h}:{crop_x}:{crop_y}",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "23",
        "-c:a", "aac",
        "-b:a", "128k",
        "-movflags", "+faststart",
        output_file
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=1800
    )

    if result.returncode != 0:
        raise Exception(result.stderr[-2000:])

    return output_file


def create_reaction_video(
    youtube_file,
    reaction_file,
    output_file,
    position,
    size,
    main_volume,
    reaction_volume
):

    positions = {
        "Bottom Right": "W-w-20:H-h-20",
        "Bottom Left": "20:H-h-20",
        "Bottom Centre": "(W-w)/2:H-h-20",
        "Top Right": "W-w-20:20",
        "Top Left": "20:20",
        "Centre": "(W-w)/2:(H-h)/2"
    }

    overlay_position = positions[position]

    reaction_width = int(1920 * size / 100)
    reaction_width -= reaction_width % 2

    # Keep reaction video within the frame
    filter_complex = (
        "[0:v]"
        "scale=1920:1080:"
        "force_original_aspect_ratio=decrease,"
        "pad=1920:1080:(ow-iw)/2:(oh-ih)/2,"
        "setsar=1[main];"

        f"[1:v]scale={reaction_width}:-2,"
        "setsar=1[reaction];"

        f"[main][reaction]overlay={overlay_position}:"
        "eof_action=pass[v];"

        f"[0:a]volume={main_volume}[a0];"
        f"[1:a]volume={reaction_volume}[a1];"

        "[a0][a1]amix=inputs=2:"
        "duration=first:"
        "dropout_transition=2[a]"
    )

    command = [
        "ffmpeg",
        "-y",

        "-i", youtube_file,
        "-i", reaction_file,

        "-filter_complex",
        filter_complex,

        "-map", "[v]",
        "-map", "[a]",

        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "23",
        "-pix_fmt", "yuv420p",

        "-c:a", "aac",
        "-b:a", "192k",

        "-shortest",
        "-movflags", "+faststart",

        output_file
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=3600
    )

    if result.returncode != 0:
        raise Exception(result.stderr[-3000:])

    if not os.path.isfile(output_file):
        raise Exception("Final video was not created.")

    if os.path.getsize(output_file) == 0:
        raise Exception("Final video is empty.")

    return output_file


# =====================================
# USER INPUT
# =====================================

youtube_url = st.text_input(
    "📺 YouTube Video URL",
    placeholder="Paste YouTube URL here"
)

uploaded_video = st.file_uploader(
    "📤 Upload Your Reaction Video",
    type=["mp4", "mov", "mkv", "avi"]
)

# =====================================
# CROP SETTINGS
# =====================================

st.divider()
st.subheader("✂️ Reaction Video Face Crop")

crop_enabled = st.checkbox(
    "Enable Face Cropping",
    value=True
)

if crop_enabled:

    col1, col2 = st.columns(2)

    with col1:
        crop_width = st.slider(
            "Crop Width (%)",
            10, 100, 40
        )

        crop_x = st.slider(
            "Horizontal Position (%)",
            0, 100, 30
        )

    with col2:
        crop_height = st.slider(
            "Crop Height (%)",
            10, 100, 40
        )

        crop_y = st.slider(
            "Vertical Position (%)",
            0, 100, 20
        )

else:

    crop_width = 100
    crop_height = 100
    crop_x = 0
    crop_y = 0


# =====================================
# REACTION POSITION
# =====================================

st.divider()
st.subheader("📍 Reaction Position")

col1, col2 = st.columns(2)

with col1:

    position = st.selectbox(
        "Select Position",
        [
            "Bottom Right",
            "Bottom Left",
            "Bottom Centre",
            "Top Right",
            "Top Left",
            "Centre"
        ]
    )

with col2:

    size = st.slider(
        "Reaction Video Size (%)",
        10, 45, 25
    )


# =====================================
# AUDIO SETTINGS
# =====================================

st.divider()
st.subheader("🔊 Audio Settings")

col1, col2 = st.columns(2)

with col1:

    main_volume = st.slider(
        "YouTube Audio Volume",
        0.0, 2.0, 1.0, 0.1
    )

with col2:

    reaction_volume = st.slider(
        "Reaction Audio Volume",
        0.0, 2.0, 1.0, 0.1
    )


# =====================================
# GENERATE BUTTON
# =====================================

st.divider()

if st.button(
    "🚀 Generate Reaction Video",
    type="primary",
    use_container_width=True
):

    if not youtube_url.strip():

        st.error("Please enter YouTube video URL.")

    elif uploaded_video is None:

        st.error("Please upload your reaction video.")

    else:

        temp_dir = tempfile.mkdtemp(
            prefix="reaction_"
        )

        try:

            progress = st.progress(0)
            status = st.empty()

            # ---------------------------------
            # SAVE UPLOAD
            # ---------------------------------

            status.info("Saving reaction video...")

            reaction_file = os.path.join(
                temp_dir,
                "reaction.mp4"
            )

            with open(reaction_file, "wb") as f:
                f.write(uploaded_video.getbuffer())

            progress.progress(10)

            # ---------------------------------
            # DOWNLOAD YOUTUBE
            # ---------------------------------

            status.info(
                "Downloading YouTube source video..."
            )

            youtube_file = download_youtube_video(
                youtube_url,
                temp_dir
            )

            progress.progress(40)

            # ---------------------------------
            # CHECK MEDIA
            # ---------------------------------

            main_info = get_media_info(
                youtube_file
            )

            reaction_info = get_media_info(
                reaction_file
            )

            if not main_info["video"]:
                raise Exception("Source has no video stream.")

            if not main_info["audio"]:
                raise Exception(
                    "Source video has no audio stream."
                )

            if not reaction_info["video"]:
                raise Exception(
                    "Reaction video has no video stream."
                )

            if not reaction_info["audio"]:
                raise Exception(
                    "Reaction video has no audio stream."
                )

            progress.progress(50)

            # ---------------------------------
            # CROP REACTION
            # ---------------------------------

            if crop_enabled:

                status.info(
                    "Cropping your reaction video..."
                )

                cropped_file = os.path.join(
                    temp_dir,
                    "cropped_reaction.mp4"
                )

                crop_reaction_video(
                    reaction_file,
                    cropped_file,
                    crop_width,
                    crop_height,
                    crop_x,
                    crop_y
                )

                reaction_file = cropped_file

            progress.progress(65)

            # ---------------------------------
            # CREATE FINAL VIDEO
            # ---------------------------------

            status.info(
                "Combining both videos..."
            )

            output_file = os.path.join(
                temp_dir,
                "final_reaction.mp4"
            )

            create_reaction_video(
                youtube_file,
                reaction_file,
                output_file,
                position,
                size,
                main_volume,
                reaction_volume
            )

            progress.progress(100)

            status.success(
                "Reaction video generated successfully! 🎉"
            )

            # ---------------------------------
            # PREVIEW
            # ---------------------------------

            st.divider()
            st.subheader("🎥 Final Video Preview")

            st.video(output_file)

            # ---------------------------------
            # DOWNLOAD
            # ---------------------------------

            with open(output_file, "rb") as f:
                video_data = f.read()

            st.download_button(
                label="⬇️ Download Final Reaction Video",
                data=video_data,
                file_name="final_reaction_video.mp4",
                mime="video/mp4",
                use_container_width=True,
                type="primary"
            )

            st.success(
                "Your final video is ready for download!"
            )

        except subprocess.TimeoutExpired:

            st.error(
                "Processing timed out. Try a shorter video."
            )

        except Exception as e:

            st.error(
                f"Processing Error: {str(e)}"
            )

        finally:

            # Download data is held in Streamlit memory.
            shutil.rmtree(
                temp_dir,
                ignore_errors=True
            )


# =====================================
# FOOTER
# =====================================

st.divider()

st.caption(
    "Reaction Video Maker | Streamlit + FFmpeg + yt-dlp"
)
