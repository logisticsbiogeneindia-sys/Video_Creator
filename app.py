
import cv2
import streamlit as st
from PIL import Image
from streamlit_cropper import st_cropper
import tempfile
import os

st.subheader("🎬 Professional Face Crop Editor")

# Extract a frame from uploaded video
def extract_frame(video_path, seconds=1):
    cap = cv2.VideoCapture(video_path)

    cap.set(
        cv2.CAP_PROP_POS_MSEC,
        seconds * 1000
    )

    success, frame = cap.read()
    cap.release()

    if not success:
        return None

    frame = cv2.cvtColor(
        frame,
        cv2.COLOR_BGR2RGB
    )

    return Image.fromarray(frame)


if uploaded_video:

    # Save video for preview
    preview_file = os.path.join(
        tempfile.gettempdir(),
        "reaction_editor_preview.mp4"
    )

    with open(preview_file, "wb") as f:
        f.write(uploaded_video.getbuffer())

    st.markdown("### Original video")

    st.video(preview_file)

    # Choose frame timestamp
    cap = cv2.VideoCapture(preview_file)

    duration = (
        cap.get(cv2.CAP_PROP_FRAME_COUNT) /
        max(cap.get(cv2.CAP_PROP_FPS), 1)
    )

    cap.release()

    timestamp = st.slider(
        "Select frame for cropping",
        0.0,
        float(max(duration, 0.1)),
        min(1.0, float(duration)),
        0.5
    )

    frame = extract_frame(
        preview_file,
        timestamp
    )

    if frame:

        st.markdown("### Drag crop rectangle around your face")

        crop_box = st_cropper(
            frame,
            realtime_update=True,
            box_color="#00FF00",
            aspect_ratio=None,
            return_type="box"
        )

        if crop_box and crop_box["width"] > 0:

            st.session_state["face_crop"] = {
                "left": crop_box["left"],
                "top": crop_box["top"],
                "width": crop_box["width"],
                "height": crop_box["height"],
                "frame_width": frame.width,
                "frame_height": frame.height
            }

            st.success("Face crop area selected!")

            st.image(
                frame.crop((
                    crop_box["left"],
                    crop_box["top"],
                    crop_box["left"] + crop_box["width"],
                    crop_box["top"] + crop_box["height"]
                )),
                caption="Selected face area",
                width=300
            )
