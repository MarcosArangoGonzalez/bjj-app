"use client";

interface FeedSearchBarProps {
  query: string;
  onQueryChange: (value: string) => void;
  availableTags: string[];
  selectedTags: string[];
  showAllHint: boolean;
  onTagToggle: (tag: string) => void;
  onClearFilters: () => void;
}

export default function FeedSearchBar({
  query,
  onQueryChange,
  availableTags,
  selectedTags,
  showAllHint,
  onTagToggle,
  onClearFilters,
}: FeedSearchBarProps) {
  return (
    <section className="bg-[#111] border border-white/5 rounded-2xl p-4 md:p-6 mb-8">
      <div className="flex flex-col gap-4">
        <div className="flex items-center justify-between gap-3">
          <h2 className="text-white font-semibold">Search techniques</h2>
          <button
            onClick={onClearFilters}
            className="text-xs px-3 py-1.5 rounded-lg border border-white/10 text-slate-300 hover:text-white hover:border-white/20 transition-colors"
          >
            Clear
          </button>
        </div>
        <input
          type="text"
          value={query}
          onChange={(e) => onQueryChange(e.target.value)}
          placeholder="Search by title, description, author or tag..."
          className="w-full bg-black/20 border border-white/10 rounded-xl px-4 py-3 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-indigo-500/50"
        />
        <div className="flex flex-wrap gap-2">
          {availableTags.map((tag) => {
            const active = selectedTags.includes(tag);
            return (
              <button
                key={tag}
                onClick={() => onTagToggle(tag)}
                className={`px-3 py-1.5 rounded-full border text-xs font-semibold transition-colors ${
                  active
                    ? "bg-indigo-500/20 border-indigo-400/40 text-indigo-300"
                    : "bg-white/0 border-white/10 text-slate-400 hover:text-white hover:border-white/20"
                }`}
              >
                #{tag}
              </button>
            );
          })}
        </div>
        <p className="text-[11px] text-slate-500">
          {showAllHint
            ? "Showing top tags by frequency. Select one to refine related tags."
            : "Showing related tags based on your current selection."}
        </p>
      </div>
    </section>
  );
}
