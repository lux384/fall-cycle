import Dashboard from "./pages/Dashboard";

// export default function App() {
//   return <Dashboard />;
// }

export default function App() {
  return (
    <div className="min-h-screen bg-slate-50 p-6">
      <h1 className="text-2xl font-bold">Tailwind v4 OK</h1>
      <button className="mt-4 px-4 py-2 rounded-xl bg-slate-900 text-white">
        Test
      </button>
      <div className="bg-red-500 md:bg-green-500 lg:bg-blue-500 p-6">
        Resize me
      </div>
    </div>
  )
}
