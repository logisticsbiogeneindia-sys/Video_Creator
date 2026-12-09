
import streamlit as st
import yt_dlp
import subprocess
import tempfile
import os
import shutil
import time

st.set_page_config(
    page_title="Reaction Video Maker",
    page_icon="🎬",
    layout="wide"
)

st.title("🎬 Reaction Video Maker")
st.caption("Create professional reaction videos online")

st.divider()

# -----------------------------
# USER INPUT
# -----------------------------

youtube_url = st.text_input(
    "YouTube Video URL",
    placeholder="Paste YouTube video link here..."
)

uploaded_video = st.file_uploader(
    "Upload Your Reaction Video",
    type=["mp4", "mov", "mkv", "avi"]
)

col1, col2 = st.columns(2)

with col1:
    position = st.selectbox(
        "Reaction Position",
        [
            "Bottom Right",
            "Bottom Left",
            "Top Right",
            "Top Left"
        ]
    )

with col2:
    size = st.slider(
        "Reaction Video Size",
        15, 45, 25
    )

st.subheader("Audio Settings")

col1, col2 = st.columns(2)

with col1:
    main_volume = st.slider(
        "YouTube Audio",
        0.0, 2.0, 1.0, 0.1
    )

with col2:
    reaction_volume = st.slider(
        "Reaction Audio",
        0.0, 2.0, 1.0, 0.1
    )

st.divider()

# -----------------------------
# PROCESS VIDEO
# -----------------------------

if st.button(
    "🚀 Generate Reaction Video",
    type="primary",
    use_container_width=True
):

    if not youtube_url.strip():
        st.error("Please enter YouTube URL.")

    elif uploaded_video is None:
        st.error("Please upload reaction video.")

    else:

        temp_dir = tempfile.mkdtemp(prefix="reaction_")

        try:

            youtube_file = os.path.join(
                temp_dir, "youtube.mp4"
            )

            reaction_file = os.path.join(
                temp_dir, "reaction.mp4"
            )

            output_file = os.path.join(
                temp_dir, "final_video.mp4"
            )

            progress = st.progress(0)
            status = st.empty()

            # Save uploaded video
            status.info("Saving uploaded video...")

            with open(reaction_file, "wb") as f:
                f.write(uploaded_video.getbuffer())

            progress.progress(10)

            # Download YouTube video
            status.info("Downloading authorized source video...")

            ydl_opts = {
                "format": "best[ext=mp4]/best",
                "outtmpl": youtube_file,
                "noplaylist": True,
                "quiet": True,
                "no_warnings": True
            }

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([youtube_url])

            if not os.path.exists(youtube_file):
                raise Exception("Source video download failed.")

            progress.progress(40)

            # Position
            positions = {
                "Bottom Right": "W-w-20:H-h-20",
                "Bottom Left": "20:H-h-20",
                "Top Right": "W-w-20:20",
                "Top Left": "20:20"
            }

            overlay = positions[position]

            # FFmpeg filter
            filter_complex = (
                "[0:v]scale=1920:1080:"
                "force_original_aspect_ratio=decrease,"
                "pad=1920:1080:(ow-iw)/2:(oh-ih)/2,"
                "setsar=1[main];"

                f"[1:v]scale=480:270:force_original_aspect_ratio=decrease,"
                f"scale=iw*{size/25}:ih*{size/25},"
                "setsar=1[reaction];"

                f"[main][reaction]overlay={overlay}:eof_action=pass[v];"

                f"[0:a]volume={main_volume}[a0];"
                f"[1:a]volume={reaction_volume}[a1];"
                "[a0][a1]amix=inputs=2:duration=first:"
                "dropout_transition=2[a]"
            )

            # Process
            status.info("Combining videos. Please wait...")

            command = [
                "ffmpeg",
                "-y",
                "-i", youtube_file,
                "-i", reaction_file,
                "-filter_complex", filter_complex,
                "-map", "[v]",
                "-map", "[a]",
                "-c:v", "libx264",
                "-preset", "veryfast",
                "-crf", "23",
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
                raise Exception(result.stderr[-2500:])

            if not os.path.exists(output_file):
                raise Exception("Final video was not generated.")

            progress.progress(100)
            status.success("Your video is ready!")

            # Preview
            st.subheader("🎥 Final Video Preview")

            st.video(output_file)

            # Download
            st.subheader("⬇️ Download Your Video")

            with open(output_file, "rb") as f:

                st.download_button(
                    label="Download Final Reaction Video",
                    data=f,
                    file_name="final_reaction_video.mp4",
                    mime="video/mp4",
                    use_container_width=True,
                    type="primary"
                )

            st.success("Video successfully generated!")

        except subprocess.TimeoutExpired:
            st.error("Processing timed out. Try a shorter video.")

        except Exception as e:
            st.error(f"Processing Error: {str(e)}")

        finally:
            # Keep output available until Streamlit reruns
            # Download data is loaded into the download button.
            pass

# -----------------------------
# FOOTER
# -----------------------------

st.divider()

st.caption(
    "Reaction Video Maker | Powered by Streamlit and FFmpeg"
)
