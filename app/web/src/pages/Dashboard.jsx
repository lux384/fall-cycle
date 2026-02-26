import { useEffect, useMemo, useRef, useState } from "react";
import VideoPlayer from "../components/VideoPlayer";

function cls(...parts) {
  return parts.filter(Boolean).join(" ");
}

export default function Dashboard() {
  const [file, setFile] = useState(null);
  const [phase, setPhase] = useState("idle"); // idle | processing | ready
  const videoRef = useRef(null);

  const [videoUrl, setVideoUrl] = useState(null);

  useEffect(() => {
    if (!file) {
      setVideoUrl(null);
      return;
    }

    const url = URL.createObjectURL(file);
    setVideoUrl(url);

    return () => URL.revokeObjectURL(url);
  }, [file]);

  useEffect(() => {
    if (phase === "ready" && videoRef.current) {
      videoRef.current.load();
    }
  }, [phase, videoUrl]);

  const [sidebarOpen, setSidebarOpen] = useState(false);
  function openSidebar() { setSidebarOpen(true); }
  function closeSidebar() { setSidebarOpen(false); }

  function cls(...parts) {
    return parts.filter(Boolean).join(" ");
  }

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
    }, 1200);
  }

  function SidebarContent() {
    return (
      <>
        <h2 className="text-white font-extrabold text-xl leading-tight">
          Fall Phase Classification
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
      </>
    );
  }

  return (
    <div className="min-h-screen" style={{ background: "var(--milkyway)" }}>
      {/* TOP BAR */}
      <header
        className="h-20 w-full sm:h-24 flex items-center px-2 sm:px-3 lg:px-10"
        style={{ background: "var(--planetary)" }}
      >
        <div className="w-full mx-auto grid grid-cols-[auto_1fr_auto] items-center gap-3">
          {/* Left: TIP logo */}
          <div className="flex items-center gap-3">
            <div
              className="h-12 w-12 sm:h-14 sm:w-14 rounded-md overflow-hidden border"
              style={{ borderColor: "rgba(255,255,255,0.35)", background: "var(--milkyway)" }}
              title="TIP Logo"
            >
              <img
                src="./images/tip-logo.png"
                alt="TIP Logo"
                className="h-full w-full object-contain p-1"
                onError={(e) => {
                  e.currentTarget.style.display = "none";
                }}
              />
              <div className="h-full w-full grid place-items-center font-black text-xs">
                T.I.P
              </div>
            </div>
          </div>

          {/* Center: Title */}
          <div className="text-center">
            <h1 className="text-white font-extrabold tracking-wide text-2xl sm:text-3xl">
              Fall Sight
            </h1>
          </div>

          {/* Right: GitHub + Hamburger (hamburger hidden on lg+) */}
          <div className="flex justify-end items-center gap-2 sm:gap-3">
            {/* GitHub */}
            <a
              href="#"
              className="h-12 w-12 sm:h-14 sm:w-14 rounded-full border grid place-items-center"
              style={{
                background: "var(--milkyway)",
                borderColor: "rgba(0,0,0,0.25)",
              }}
              title="GitHub"
            >
              {/* simple GitHub icon */}
              <svg viewBox="0 0 24 24" className="h-6 w-6" fill="currentColor" style={{ color: "var(--galaxy)" }}>
                <path d="M12 .5C5.73.5.75 5.73.75 12.18c0 5.15 3.44 9.52 8.2 11.06.6.12.82-.27.82-.58v-2.2c-3.34.75-4.04-1.66-4.04-1.66-.55-1.44-1.35-1.82-1.35-1.82-1.1-.77.08-.76.08-.76 1.22.09 1.86 1.28 1.86 1.28 1.08 1.91 2.83 1.36 3.52 1.04.11-.81.42-1.36.76-1.67-2.67-.31-5.47-1.38-5.47-6.13 0-1.35.46-2.46 1.23-3.33-.12-.31-.54-1.56.12-3.25 0 0 1.01-.33 3.3 1.27.96-.27 1.98-.4 3-.41 1.02.01 2.04.14 3 .41 2.29-1.6 3.3-1.27 3.3-1.27.66 1.69.24 2.94.12 3.25.77.87 1.23 1.98 1.23 3.33 0 4.77-2.81 5.82-5.49 6.12.44.39.82 1.15.82 2.31v3.42c0 .31.22.7.83.58 4.76-1.54 8.2-5.91 8.2-11.06C23.25 5.73 18.27.5 12 .5z"/>
              </svg>
            </a>

            {/* Hamburger: only sm/md, hidden on lg+ */}
            <button
              onClick={openSidebar}
              className="lg:hidden h-12 w-12 sm:h-14 sm:w-14 rounded-full border grid place-items-center"
              style={{
                background: "var(--milkyway)",
                borderColor: "rgba(0,0,0,0.25)",
              }}
              type="button"
              title="Open Fall Phase Classification"
            >
              {/* hamburger icon */}
              <svg viewBox="0 0 24 24" className="h-6 w-6" fill="none" stroke="currentColor" strokeWidth="2" style={{ color: "var(--galaxy)" }}>
                <path strokeLinecap="round" d="M4 6h16M4 12h16M4 18h16" />
              </svg>
            </button>
          </div>
        </div>
      </header>

      {/* MOBILE SIDEBAR DRAWER (sm/md) */}
      <div className={cls("lg:hidden", sidebarOpen ? "" : "pointer-events-none")}>
        {/* backdrop */}
        <div
          className={cls(
            "fixed inset-0 z-40 transition-opacity",
            sidebarOpen ? "opacity-100" : "opacity-0"
          )}
          style={{ background: "rgba(0,0,0,0.35)" }}
          onClick={closeSidebar}
        />

        {/* drawer */}
        <div
          className={cls(
            "fixed z-50 top-0 left-0 h-full w-[320px] max-w-[85vw] transition-transform",
            sidebarOpen ? "translate-x-0" : "-translate-x-full"
          )}
          style={{ background: "var(--universe)" }}
          role="dialog"
          aria-modal="true"
        >
          <div className="p-4 flex items-center justify-between border-b" style={{ borderColor: "rgba(255,255,255,0.25)" }}>
            <div className="text-white font-extrabold">About</div>
            <button
              onClick={closeSidebar}
              className="h-10 w-10 rounded-full border grid place-items-center"
              style={{ background: "rgba(255,255,255,0.12)", borderColor: "rgba(255,255,255,0.25)" }}
              type="button"
              title="Close"
            >
              <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="white" strokeWidth="2">
                <path strokeLinecap="round" d="M6 6l12 12M18 6L6 18" />
              </svg>
            </button>
          </div>

          <div className="p-5">
            <SidebarContent />
          </div>
        </div>
      </div>

      {/* BODY */}
      <div className="mx-auto w-full">
        {/* Responsive layout:
            - Mobile: sidebar stacks on top
            - Desktop: sidebar left, main right
        */}
        <div className="grid grid-cols-1 lg:grid-cols-[320px_1fr]">
          {/* SIDEBAR */}
          <aside
            className="hidden lg:block p-5 sm:p-6 min-h-[calc(100vh-6rem)]"
            style={{ background: "var(--universe)" }}
          >
            <h2 className="text-white font-extrabold text-xl leading-tight">
              Fall Phase Classification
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
          <main className="p-3 sm:p-6">
            {/* Main panel background */}
            <div
              className="relative rounded-xl p-3 sm:p-6 min-h-[calc(100vh-5rem)] sm:min-h-[calc(100vh-6rem)]"
              style={{ background: "var(--milkyway)" }}
            >
              {/* Upload Zone */}
              <div
                className={cls(
                  "rounded-[32px] border",
                  "grid place-items-center text-center px-3 sm:px-8",
                  "shadow-lg transition-all duration-300",
                  phase === "ready"
                    ? "min-h-[280px] sm:min-h-[500px]"
                    : "min-h-[340px] sm:min-h-[calc(100vh-14rem)]"
                )}
                style={{
                  borderColor: "rgba(8,31,92,0.08)",
                  background: "linear-gradient(145deg, var(--meteor), var(--milkyway))",
                }}
                onDrop={onDrop}
                onDragOver={onDragOver}
              >
                {phase === "ready" ? (
                  <div className="playerCard w-full max-w-3xl">
                    {/* VIDEO FRAME ONLY */}
                    <div className="playerBox">
                      <video
                        ref={videoRef}
                        controls
                        src={videoUrl}
                      />
                    </div>

                    {/* META ROW OUTSIDE THE FRAME */}
                    <div className="playerMetaRow">
                      <div className="loadedText">
                        Loaded: <span className="font-semibold">{file?.name}</span>
                      </div>

                      <button
                        type="button"
                        onClick={() => { setFile(null); setPhase("idle"); }}
                        className="uploadAnotherBtn px-4 py-2 rounded-xl text-sm font-semibold border bg-white"
                        style={{ borderColor: "rgba(8,31,92,0.18)", color: "var(--galaxy)" }}
                      >
                        Upload Another
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="max-w-md">
                    <div className="mx-auto w-fit px-5 py-3">
                      <div className="flex items-center gap-3">
                        <span className="text-5xl">🎬</span>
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

              {/* Process button: close on mobile, floating on desktop */}
              <div className="mt-4 flex justify-end lg:absolute lg:bottom-5 lg:right-5 lg:mt-0">
                <button
                  type="button"
                  onClick={onProcess}
                  disabled={phase === "processing"}
                  className={cls(
                    "px-6 py-3 rounded-full font-extrabold text-sm sm:text-base shadow-sm transition",
                    phase === "processing" ? "opacity-80" : "hover:opacity-95"
                  )}
                  style={{ background: "var(--planetary)", color: "white" }}
                >
                  {phase === "processing" ? "Processing..." : "Process Video"}
                </button>
              </div>
            </div>
          </main>
        </div>
      </div>
    </div>
  );
}
