
import streamlit as st
import yt_dlp
import subprocess
import tempfile
import os
import glob
import shutil
import time

# ---------------------------------
# PAGE CONFIG
# ---------------------------------

st.set_page_config(
    page_title="Reaction Video Maker",
    page_icon="🎬",
    layout="wide"
)

st.title("🎬 Reaction Video Maker")
st.caption("Create your own reaction videos online")

st.divider()

# ---------------------------------
# INPUT SECTION
# ---------------------------------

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
        "Reaction Video Position",
        [
            "Bottom Right",
            "Bottom Left",
            "Top Right",
            "Top Left"
        ]
    )

with col2:
    size = st.slider(
        "Reaction Video Size (%)",
        min_value=15,
        max_value=45,
        value=25
    )

st.subheader("Audio Settings")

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

st.divider()

# ---------------------------------
# VIDEO PROCESSING
# ---------------------------------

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

            reaction_file = os.path.join(
                temp_dir,
                "reaction.mp4"
            )

            output_file = os.path.join(
                temp_dir,
                "final_reaction.mp4"
            )

            progress = st.progress(0)
            status = st.empty()

            # ---------------------------------
            # SAVE REACTION VIDEO
            # ---------------------------------

            status.info("Saving uploaded reaction video...")

            with open(reaction_file, "wb") as f:
                f.write(uploaded_video.getbuffer())

            progress.progress(10)

            # ---------------------------------
            # DOWNLOAD YOUTUBE VIDEO
            # ---------------------------------

            status.info("Downloading YouTube video...")

            ydl_opts = {
                "format": "bv*+ba/b",
                "outtmpl": os.path.join(
                    temp_dir,
                    "youtube.%(ext)s"
                ),
                "merge_output_format": "mp4",
                "noplaylist": True,
                "quiet": True,
                "no_warnings": True,
                "retries": 5,
                "fragment_retries": 5,
                "socket_timeout": 30
            }

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([youtube_url])

            # Find downloaded video
            possible_files = glob.glob(
                os.path.join(temp_dir, "youtube.*")
            )

            possible_files = [
                f for f in possible_files
                if os.path.isfile(f)
                and not f.endswith((".part", ".ytdl"))
            ]

            if not possible_files:
                raise Exception(
                    "YouTube video download failed."
                )

            youtube_file = possible_files[0]

            progress.progress(40)

            # ---------------------------------
            # GET VIDEO INFORMATION
            # ---------------------------------

            status.info("Checking video files...")

            def get_media_info(path):
                result = subprocess.run(
                    [
                        "ffprobe",
                        "-v", "error",
                        "-show_entries",
                        "stream=codec_type",
                        "-of", "csv=p=0",
                        path
                    ],
                    capture_output=True,
                    text=True,
                    check=True
                )

                streams = result.stdout.lower()

                return {
                    "video": "video" in streams,
                    "audio": "audio" in streams
                }

            main_info = get_media_info(youtube_file)
            reaction_info = get_media_info(reaction_file)

            if not main_info["video"]:
                raise Exception(
                    "YouTube source has no video stream."
                )

            if not reaction_info["video"]:
                raise Exception(
                    "Reaction upload has no video stream."
                )

            if not main_info["audio"]:
                raise Exception(
                    "YouTube video has no audio track."
                )

            if not reaction_info["audio"]:
                raise Exception(
                    "Reaction video has no audio track."
                )

            progress.progress(50)

            # ---------------------------------
            # POSITION
            # ---------------------------------

            positions = {
                "Bottom Right": "W-w-20:H-h-20",
                "Bottom Left": "20:H-h-20",
                "Top Right": "W-w-20:20",
                "Top Left": "20:20"
            }

            overlay_position = positions[position]

            # ---------------------------------
            # VIDEO FILTER
            # ---------------------------------

            reaction_width = int(
                1920 * size / 100
            )

            reaction_height = -2

            filter_complex = (
                "[0:v]"
                "scale=1920:1080:"
                "force_original_aspect_ratio=decrease,"
                "pad=1920:1080:(ow-iw)/2:(oh-ih)/2,"
                "setsar=1[main];"

                f"[1:v]scale={reaction_width}:{reaction_height},"
                "setsar=1[reaction];"

                f"[main][reaction]overlay={overlay_position}:"
                "eof_action=pass[v];"

                f"[0:a]volume={main_volume},"
                "aresample=async=1:first_pts=0[a0];"

                f"[1:a]volume={reaction_volume},"
                "aresample=async=1:first_pts=0[a1];"

                "[a0][a1]amix=inputs=2:"
                "duration=first:"
                "dropout_transition=2[a]"
            )

            # ---------------------------------
            # FFMPEG COMMAND
            # ---------------------------------

            status.info(
                "Combining YouTube and reaction videos..."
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
                raise Exception(
                    result.stderr[-3000:]
                )

            if not os.path.exists(output_file):
                raise Exception(
                    "Final video was not generated."
                )

            if os.path.getsize(output_file) == 0:
                raise Exception(
                    "Generated video is empty."
                )

            progress.progress(100)

            status.success(
                "Your Reaction Video is Ready! 🎉"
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

            st.subheader("⬇️ Download Final Video")

            with open(output_file, "rb") as f:

                video_data = f.read()

            st.download_button(
                label="⬇️ Download Reaction Video",
                data=video_data,
                file_name="final_reaction_video.mp4",
                mime="video/mp4",
                use_container_width=True,
                type="primary"
            )

            st.success(
                "Video successfully generated!"
            )

            # ---------------------------------
            # CLEANUP
            # ---------------------------------

            # Download data is already held in memory.
            # Remove temporary files after generation.
            shutil.rmtree(
                temp_dir,
                ignore_errors=True
            )

        except subprocess.TimeoutExpired:

            shutil.rmtree(
                temp_dir,
                ignore_errors=True
            )

            st.error(
                "Video processing timed out. "
                "Please try a shorter video."
            )

        except Exception as e:

            shutil.rmtree(
                temp_dir,
                ignore_errors=True
            )

            st.error(
                f"Processing Error: {str(e)}"
            )

# ---------------------------------
# FOOTER
# ---------------------------------

st.divider()

st.caption(
    "Reaction Video Maker | Streamlit + FFmpeg + yt-dlp"
)
