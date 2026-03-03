export default function Navbar({ onAboutToggle, onLogoClick }) {
  return (
    <header className="sticky top-0 z-40 w-full bg-planetary shadow-md shadow-galaxy/20">
      <div className="max-w-full mx-auto px-4 h-14 sm:h-20 flex items-center justify-between">
        {/* Logo */}
        <button
          onClick={onLogoClick}
          className="flex items-center gap-2.5 group"
        >
        <div className="rounded-xl w-10 h-10 sm:w-12 sm:h-12 bg-milkyway flex items-center justify-center">
          <img
            src="/images/tip-logo.png"
            alt="TIP logo"
            className="w-8 h-8 sm:w-10 sm:h-10 object-contain"
          />
        </div>
          <span className="font-display font-bold text-xl sm:text-3xl text-milkyway shadow-galaxy/20 tracking-tight group-hover:text-sky transition-colors">
            FallSight
          </span>
        </button>

        {/* Right actions */}
        <div className="flex items-center gap-2">
          {/* GitHub */}
          <a
            href="https://github.com/acnam384/fall-cycle"
            target="_blank"
            rel="noopener noreferrer"
            className="w-10 h-10 sm:w-12 sm:h-12 rounded-full flex bg-milkyway items-center justify-center text-planetary hover:text-white hover:bg-white/10 transition-all"
            aria-label="GitHub Repository"
          >
            <svg viewBox="0 0 24 24" fill="currentColor" className="w-10 h-10 sm:w-12 sm:h-12">
              <path d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.531 1.032 1.531 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0112 6.844c.85.004 1.705.115 2.504.337 1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.019 10.019 0 0022 12.017C22 6.484 17.522 2 12 2z" />
            </svg>
          </a>

          {/* Burger / About toggle */}
          <button
            onClick={onAboutToggle}
            className="w-10 h-10 sm:w-12 sm:h-12 rounded-full bg-milkyway flex items-center justify-center text-planetary hover:text-white hover:bg-white/10 transition-all"
            aria-label="About"
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="4" strokeLinecap="round" className="w-8 h-8 sm:w-10 sm:h-10">
              <line x1="4" y1="6" x2="20" y2="6" />
              <line x1="4" y1="12" x2="20" y2="12" />
              <line x1="4" y1="18" x2="20" y2="18" />
            </svg>
          </button>
        </div>
      </div>
    </header>
  )
}
