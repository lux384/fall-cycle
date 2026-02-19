import VideoPlayer from "../components/VideoPlayer";
import FiltersBar from "../components/FiltersBar";
import ChartsPanel from "../components/ChartsPanel";

export default function Dashboard() {
  return (
    <div className="min-h-screen bg-slate-50">
      
      {/* Header */}
      <header className="sticky top-0 bg-white border-b px-4 py-3">
        <div className="max-w-5xl mx-auto flex items-center justify-between">
          <h1 className="font-bold text-lg">FALL-CYCLE</h1>
          <img
            src="/assets/images/TIP_logo.png"
            alt="TIP Logo"
            className="h-8"
          />
        </div>
      </header>

      <main className="max-w-5xl mx-auto p-4 space-y-4">

        <VideoPlayer />

        <FiltersBar />

        <ChartsPanel />

      </main>
    </div>
  );
}
