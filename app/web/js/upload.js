// app/web/js/upload.js

const API_BASE = "http://127.0.0.1:8000";

const els = {
  file: document.getElementById("videoInput"),
  btn: document.getElementById("analyzeBtn"),
  status: document.getElementById("statusText"),
  video: document.getElementById("resultVideo"),
  download: document.getElementById("downloadLink"),
};

function setStatus(msg, isError = false) {
  if (!els.status) return;
  els.status.textContent = msg;
  els.status.classList.toggle("text-red-600", isError);
  els.status.classList.toggle("text-green-700", !isError);
}

function setLoading(isLoading) {
  if (!els.btn) return;
  els.btn.disabled = isLoading;
  els.btn.textContent = isLoading ? "Analyzing..." : "Analyze";
}

function toFileUrl(absolutePath) {
  // Backend returns absolute filesystem paths.
  // For security, browsers can't load local files by absolute path.
  // So: we need the backend to SERVE these files via static route.
  //
  // For now, we return null and rely on chart_payload_json contents
  // unless you add a /files endpoint (recommended).
  return null;
}

async function analyzeVideo(file) {
  const fd = new FormData();
  fd.append("file", file);

  const res = await fetch(`${API_BASE}/analyze`, {
    method: "POST",
    body: fd,
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Request failed (${res.status})`);
  }

  return res.json();
}

/**
 * Main handler
 */
async function onAnalyzeClick() {
  const file = els.file?.files?.[0];
  if (!file) {
    setStatus("Please select an MP4 file first.", true);
    return;
  }
  if (!file.name.toLowerCase().endsWith(".mp4")) {
    setStatus("Only MP4 files are supported.", true);
    return;
  }

  setStatus("Uploading video...");
  setLoading(true);

  try {
    const data = await analyzeVideo(file);

    setStatus(`Done. Run ID: ${data.run_id}`);

    // 1) Load chart payload JSON (BEST path for browser)
    // Backend currently returns absolute filesystem paths, which the browser can't fetch.
    // So we expect the backend to write chart_payload.json and then we fetch it via a static endpoint.
    //
    // TEMP workaround:
    // - If your charts.js can accept payload directly from response, use that.
    // But the response only contains the path, not the file contents.
    //
    // Recommended fix: add FastAPI static file serving for backend/storage/runs.
    //
    // For now, we log everything so you can confirm structure.
    console.log("Analyze response:", data);

    // If you modify backend to include payload contents, you can do:
    // window.renderCharts(data.visualization.payload);

    // If your backend serves files, you'll set:
    // const payloadUrl = `${API_BASE}/runs/${data.run_id}/chart_payload.json`;
    // const payload = await fetch(payloadUrl).then(r => r.json());
    // window.renderCharts(payload);

    // 2) Video: same story—needs backend static serving.
    // const videoUrl = `${API_BASE}/runs/${data.run_id}/annotated.mp4`;
    // els.video.src = videoUrl;
    // els.video.load();

    // 3) Optional download link
    // if (els.download) {
    //   els.download.href = videoUrl;
    //   els.download.download = `annotated_${data.run_id}.mp4`;
    //   els.download.classList.remove("hidden");
    // }

    // Provide a helpful notice
    setStatus(
      `Done. Run ID: ${data.run_id}. Next: enable backend static file serving for annotated.mp4 + chart_payload.json.`,
      false
    );

  } catch (err) {
    console.error(err);
    setStatus(err.message || "Something went wrong.", true);
  } finally {
    setLoading(false);
  }
}

function initUpload() {
  if (!els.btn) return;
  els.btn.addEventListener("click", onAnalyzeClick);
}

document.addEventListener("DOMContentLoaded", initUpload);
