# Photo Reel Studio

A Streamlit app that turns exactly 10 uploaded photos into a short MP4 slideshow/reel with blurred backgrounds, layered photo cards, gentle zoom, optional headline and username, and a closing frame. It exports **without music**.

## Run locally

1. Install Python 3.10 or newer.
2. Extract this ZIP.
3. Open a terminal in this folder and run:

```bash
python -m venv .venv
# Windows:
.venv\\Scripts\\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
streamlit run app.py
```

4. Open the local address Streamlit prints (usually http://localhost:8501).
5. Upload exactly 10 photos and click **Generate my video**.

## Privacy

The app does not intentionally upload photos to a third-party service. When run locally, processing happens on your computer. If hosted on a cloud server, uploaded photos are sent to that server, so use a private, trusted deployment and add authentication before sharing access.

## Notes

- The first version is a close, editable interpretation of the supplied reference, not a frame-for-frame clone.
- Upload order controls photo order.
- Export is MP4/H.264, with no audio track.
