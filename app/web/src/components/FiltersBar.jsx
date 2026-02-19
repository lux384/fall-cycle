export default function FiltersBar() {
  return (
    <div className="bg-white rounded-2xl p-3 shadow-sm">
      <div className="flex flex-wrap gap-2">
        <button className="px-3 py-2 rounded-xl bg-slate-900 text-white text-sm">
          All
        </button>
        <button className="px-3 py-2 rounded-xl bg-slate-100 text-sm">
          Normal
        </button>
        <button className="px-3 py-2 rounded-xl bg-slate-100 text-sm">
          Pre-Fall
        </button>
        <button className="px-3 py-2 rounded-xl bg-slate-100 text-sm">
          Fall
        </button>
        <button className="px-3 py-2 rounded-xl bg-slate-100 text-sm">
          Post-Fall
        </button>
      </div>
    </div>
  );
}
