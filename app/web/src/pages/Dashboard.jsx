import { useMemo, useRef, useState } from "react";

function cls(...parts) {
  return parts.filter(Boolean).join(" ");
}

export default function Dashboard() {
  const [file, setFile] = useState(null);
  const [phase, setPhase] = useState("idle"); // idle | processing | ready
  const videoRef = useRef(null);

  const videoUrl = useMemo(() => {
    if (!file) return null;
    return URL.createObjectURL(file);
  }, [file]);

  function onPickFile(e) {
    const f = e.target.files?.[0] || null;
    setFile(f);
    setPhase("idle");
  }

  function onDrop(e) {
    e.preventDefault();
    const f = e.dataTransfer.files?.[0] || null;
    if (f) {
      setFile(f);
      setPhase("idle");
    }
  }

  function onDragOver(e) {
    e.preventDefault();
  }

  function onProcess() {
    if (!file) {
      alert("Upload a video first.");
      return;
    }
    setPhase("processing");
    setTimeout(() => {
      setPhase("ready");
      if (videoRef.current) videoRef.current.load();
    }, 1200);
  }

  return (
    <div className="min-h-screen" style={{ background: "var(--milkyway)" }}>
      {/* TOP BAR */}
      <header
        className="h-20 sm:h-24 flex items-center px-4 sm:px-6"
        style={{ background: "var(--planetary)" }}
      >
        <div className="w-full max-w-7xl mx-auto grid grid-cols-[auto_1fr_auto] items-center gap-3">
          {/* Left logo */}
          <div className="flex items-center gap-3">
            <div
              className="h-12 w-12 sm:h-14 sm:w-14 rounded-md overflow-hidden border"
              style={{ borderColor: "rgba(255,255,255,0.35)", background: "white" }}
              title="TIP Logo"
            >
              {/* Replace this with your real logo in /public/assets/images/TIP_logo.png */}
              <img
                src="/assets/images/TIP_logo.png"
                alt="TIP Logo"
                className="h-full w-full object-contain p-1"
                onError={(e) => {
                  // fallback if logo isn't placed yet
                  e.currentTarget.style.display = "none";
                }}
              />
              <div className="h-full w-full grid place-items-center font-black text-xs">
                T.I.P
              </div>
            </div>
          </div>

          {/* Center title */}
          <div className="text-center">
            <h1 className="text-white font-extrabold tracking-wide text-2xl sm:text-3xl">
              Fall Sight
            </h1>
          </div>

          {/* Right icon */}
          <div className="flex justify-end">
            <button
              className="h-12 w-12 sm:h-14 sm:w-14 rounded-full border grid place-items-center"
              style={{
                background: "white",
                borderColor: "rgba(0,0,0,0.25)",
              }}
              type="button"
              title="Menu"
            >
              <span className="text-xl">🧾</span>
            </button>
          </div>
        </div>
      </header>

      {/* BODY */}
      <div className="max-w-auto mx-auto">
        {/* Responsive layout:
            - Mobile: sidebar stacks on top
            - Desktop: sidebar left, main right
        */}
        <div className="grid grid-cols-1 lg:grid-cols-[320px_1fr]">
          {/* SIDEBAR */}
          <aside
            className="p-5 sm:p-6 md:max-h-screen"
            style={{ background: "var(--universe)" }}
          >
            <h2 className="text-white font-extrabold text-xl leading-tight">
              Fall Phase
              <br />
              Classification
            </h2>

            <ul className="mt-4 space-y-3 text-white text-sm leading-relaxed">
              <li>
                <span className="font-bold">• Normal</span> — Subject is standing or moving normally
                with stable posture and balanced gait.
              </li>
              <li>
                <span className="font-bold">• Pre-Fall</span> — Initial loss of balance detected.
                Body shows instability patterns indicating imminent fall.
              </li>
              <li>
                <span className="font-bold">• Fall</span> — Active fall in progress. Rapid descent
                and loss of postural control detected.
              </li>
              <li>
                <span className="font-bold">• Post-Fall</span> — Subject is on the ground after fall.
                Critical period for emergency response assessment.
              </li>
            </ul>

            <p className="mt-4 text-white/90 text-xs leading-relaxed">
              This system processes video footage to identify and classify different phases of fall
              events. It extracts skeletal keypoints and temporal information to provide
              comprehensive fall analysis for medical and safety applications.
            </p>

            <div className="mt-5">
              <button
                type="button"
                className="w-fit px-5 py-2 rounded-full text-sm font-semibold border bg-white"
                style={{ color: "var(--planetary)", borderColor: "rgba(0,0,0,0.15)" }}
              >
                Read More
              </button>
            </div>
          </aside>

          {/* MAIN AREA */}
          <section className="relative rounded-xl overflow-hidden">
            {/* Main panel background */}
            <div
              className="rounded-xl p-4 sm:p-6 min-h-[420px] sm:min-h-[520px] lg:min-h-[560px]"
              style={{ background: "var(--milkyway)" }}
            >
              {/* Upload Zone */}
              <div
                className={cls(
                  "h-full rounded-[28px] border-2 border-dashed",
                  "grid place-items-center text-center px-4"
                )}
                style={{
                  borderColor: "rgba(8,31,92,0.55)",
                  background: "rgba(255,255,255,0.30)",
                }}
                onDrop={onDrop}
                onDragOver={onDragOver}
              >
                {phase === "ready" ? (
                  <div className="w-full max-w-3xl">
                    <video
                      ref={videoRef}
                      controls
                      className="w-full rounded-2xl border"
                      style={{ borderColor: "rgba(8,31,92,0.18)" }}
                      src={videoUrl || undefined}
                    />
                    <div className="mt-3 flex flex-col sm:flex-row gap-2 sm:items-center sm:justify-between">
                      <div className="text-xs" style={{ color: "rgba(8,31,92,0.65)" }}>
                        Loaded: <span className="font-semibold">{file?.name}</span>
                      </div>
                      <button
                        type="button"
                        onClick={() => {
                          setFile(null);
                          setPhase("idle");
                        }}
                        className="px-4 py-2 rounded-xl text-sm font-semibold border bg-white"
                        style={{
                          borderColor: "rgba(8,31,92,0.18)",
                          color: "var(--galaxy)",
                        }}
                      >
                        Upload Another
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="max-w-md">
                    <div
                      className="mx-auto w-fit px-5 py-3 rounded-xl border"
                      style={{
                        background: "var(--venus)",
                        borderColor: "rgba(8,31,92,0.18)",
                      }}
                    >
                      <div className="flex items-center gap-3">
                        <span className="text-xl">🎬</span>
                        <span className="font-bold" style={{ color: "var(--galaxy)" }}>
                          Import Your Video
                        </span>
                      </div>
                    </div>

                    <p className="mt-2 text-xs" style={{ color: "rgba(8,31,92,0.65)" }}>
                      Supported formats: MP4 (we’ll validate later)
                    </p>

                    <div className="mt-4">
                      <label
                        className="inline-flex items-center justify-center px-4 py-2 rounded-xl text-sm font-semibold cursor-pointer"
                        style={{
                          background: "var(--planetary)",
                          color: "white",
                        }}
                      >
                        Choose File
                        <input
                          type="file"
                          accept="video/*"
                          onChange={onPickFile}
                          className="hidden"
                        />
                      </label>
                    </div>

                    {file ? (
                      <div
                        className="mt-3 text-xs rounded-xl px-3 py-2 border"
                        style={{
                          background: "var(--sky)",
                          borderColor: "rgba(8,31,92,0.18)",
                          color: "rgba(8,31,92,0.80)",
                        }}
                      >
                        Selected: <span className="font-semibold">{file.name}</span>
                      </div>
                    ) : (
                      <div className="mt-3 text-xs" style={{ color: "rgba(8,31,92,0.60)" }}>
                        Or drag & drop a video here
                      </div>
                    )}

                    {phase === "processing" ? (
                      <div className="mt-3 text-sm font-semibold" style={{ color: "var(--planetary)" }}>
                        Processing video...
                      </div>
                    ) : null}
                  </div>
                )}
              </div>

              {/* Process button like your mock: bottom-right */}
              <div className="absolute bottom-5 right-5">
                <button
                  type="button"
                  onClick={onProcess}
                  disabled={phase === "processing"}
                  className={cls(
                    "px-6 py-3 rounded-full font-extrabold text-sm sm:text-base shadow-sm transition",
                    phase === "processing" ? "opacity-80" : "hover:opacity-95"
                  )}
                  style={{
                    background: "var(--planetary)",
                    color: "white",
                  }}
                >
                  {phase === "processing" ? "Processing..." : "Process Video"}
                </button>
              </div>
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
