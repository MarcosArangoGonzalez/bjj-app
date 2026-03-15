"use client";

import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { useAuthStore } from "@/store/authStore";
import { Search, Grid, List, LogOut, PlayCircle } from "lucide-react";
import { INITIAL_POSTS } from "@/components/feed/seedPosts";
import { ProfileModal } from "@/components/profile/ProfileModal";

// --- Interfaces (TypeScript Estricto) ---
type BeltRank = 'BRANCA' | 'AZUL' | 'ROXA' | 'MARROM' | 'PRETA';

type BjjLevel = "white" | "blue" | "purple" | "brown" | "black";

function getLevelFromTags(tags: string[]): BjjLevel {
  const t = tags.join(" ").toLowerCase();
  if (t.includes("heel_hook") || t.includes("leg_lock")) return "brown";
  if (t.includes("flying_armbar") || t.includes("mastery")) return "black";
  if (t.includes("joint_lock") || t.includes("arm_lock")) return "purple";
  if (t.includes("guard_pass") || t.includes("sweep") || t.includes("choke")) return "blue";
  if (t.includes("fundamentals")) return "white";
  return "white";
}

function bjjLevelToRank(level: BjjLevel): BeltRank {
  switch (level) {
    case "white": return 'BRANCA';
    case "blue": return 'AZUL';
    case "purple": return 'ROXA';
    case "brown": return 'MARROM';
    case "black": return 'PRETA';
    default: return 'BRANCA';
  }
}

interface VideoPost {
  id: string;
  title: string;
  author: string;
  thumbnail: string;
  duration: string;
  beltTag: BeltRank;
  tags: string[];
}

interface Suggestion {
  tag: string;
  count: number;
}

// --- Utilidades de Estilo ---
const getBeltColor = (rank: BeltRank): string => {
  switch (rank) {
    case 'BRANCA': return 'bg-slate-200 text-slate-900 border-slate-300';
    case 'AZUL': return 'bg-blue-600 text-white border-blue-500';
    case 'ROXA': return 'bg-purple-600 text-white border-purple-500';
    case 'MARROM': return 'bg-amber-800 text-white border-amber-700';
    case 'PRETA': return 'bg-slate-900 text-slate-200 border-slate-700';
    default: return 'bg-slate-800 text-slate-300 border-slate-700';
  }
};

// --- Componentes Atómicos ---
const SkeletonCard = () => (
  <div className="flex flex-col gap-3 p-3 border border-slate-800/60 rounded-sm bg-slate-900/20 animate-pulse">
    <div className="w-full aspect-[16/9] bg-slate-800/50 rounded-sm"></div>
    <div className="space-y-2 mt-2">
      <div className="h-5 bg-slate-800/50 rounded-sm w-full"></div>
      <div className="h-4 bg-slate-800/50 rounded-sm w-2/3"></div>
      <div className="flex gap-2 pt-2">
        <div className="h-5 w-12 bg-slate-800/50 rounded-sm"></div>
        <div className="h-5 w-16 bg-slate-800/50 rounded-sm"></div>
      </div>
    </div>
  </div>
);

const VideoCard = ({ post }: { post: VideoPost }) => (
  <article className="group flex flex-col gap-3 border border-slate-800/40 rounded-sm bg-slate-950/50 hover:bg-slate-900/80 transition-all duration-200 cursor-pointer overflow-hidden pb-3">
    {/* Thumbnail Container */}
    <div className="relative w-full aspect-[16/9] bg-slate-900 overflow-hidden border-b border-slate-800/60">
      <img 
        src={post.thumbnail || "https://images.unsplash.com/photo-1564415315949-27bf6cebd3eb?auto=format&fit=crop&q=80&w=600&h=350"} 
        alt={post.title} 
        className="w-full h-full object-cover opacity-85 group-hover:opacity-100 transition-all duration-500 group-hover:scale-105"
        loading="lazy"
      />
      
      {/* Duration Badge */}
      <div className="absolute bottom-2 right-2 px-1.5 py-0.5 bg-black/80 backdrop-blur-md text-[10px] font-bold text-white rounded-sm tracking-wider">
        {post.duration}
      </div>
      
      {/* Overlay Play */}
      <div className="absolute inset-0 flex items-center justify-center bg-black/40 opacity-0 group-hover:opacity-100 transition-opacity duration-300">
        <PlayCircle className="w-12 h-12 text-white/90 drop-shadow-lg" strokeWidth={1.5} />
      </div>
    </div>

    {/* Content */}
    <div className="flex flex-col px-3 space-y-1">
      <h3 className="text-sm font-semibold text-slate-100 leading-tight line-clamp-2 group-hover:text-amber-400 transition-colors">
        {post.title}
      </h3>
      
      <p className="text-xs text-slate-400 font-medium">
        Prof. {post.author}
      </p>

      {/* Tags & Belt */}
      <div className="flex flex-wrap items-center gap-2 pt-2">
        <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded-sm border uppercase tracking-wider leading-none ${getBeltColor(post.beltTag)}`}>
          {post.beltTag}
        </span>
        {post.tags.slice(0, 3).map(tag => (
          <span key={tag} className="text-[11px] text-slate-500 hover:text-slate-300 transition-colors">
            {tag}
          </span>
        ))}
      </div>
    </div>
  </article>
);

// --- Componente Principal ---
export default function HomePage() {
  const { user, clearAuth } = useAuthStore();
  const router = useRouter();
  
  const [query, setQuery] = useState("");
  const [activeFilters, setActiveFilters] = useState<string[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [activeNav, setActiveNav] = useState('explorar');
  const [mounted, setMounted] = useState(false);
  const [showProfileModal, setShowProfileModal] = useState(false);

  useEffect(() => {
    setMounted(true);
    const timer = setTimeout(() => setIsLoading(false), 800);
    return () => clearTimeout(timer);
  }, []);

  useEffect(() => {
    if (mounted && !user) {
      router.replace("/login");
    }
  }, [mounted, user, router]);

  const videos = useMemo(() => {
    return INITIAL_POSTS.map((post) => ({
      id: String(post.id),
      title: post.title,
      description: post.content,
      author: post.author,
      duration: "10:00",
      beltTag: bjjLevelToRank(getLevelFromTags(post.tags)),
      tags: post.tags.map((t) => `#${t}`),
      thumbnail: post.media?.[0]?.type === "youtube"
          ? `https://img.youtube.com/vi/${post.media[0].embedId}/hqdefault.jpg`
          : "https://images.unsplash.com/photo-1564415315949-27bf6cebd3eb?auto=format&fit=crop&q=80&w=600&h=350",
    }));
  }, []);

  const filteredVideos = useMemo(() => {
    const q = query.trim().toLowerCase();
    return videos.filter((v) => {
      const textMatch =
        !q ||
        v.title.toLowerCase().includes(q) ||
        v.author.toLowerCase().includes(q) ||
        v.description.toLowerCase().includes(q) ||
        v.tags.some((tag) => tag.toLowerCase().includes(q));
      const tagsMatch = activeFilters.every((f) => v.tags.includes(f));
      return textMatch && tagsMatch;
    });
  }, [videos, query, activeFilters]);

  // Convert array of tags to SUGGESTIONS format based on actual filtered posts frequency
  const SUGGESTIONS = useMemo(() => {
    const tagCounts: Record<string, number> = {};
    filteredVideos.forEach((v) => {
      v.tags.forEach((t) => {
        if (!activeFilters.includes(t)) {
          tagCounts[t] = (tagCounts[t] || 0) + 1;
        }
      });
    });

    return Object.entries(tagCounts)
      .map(([tag, count]) => ({ tag, count }))
      .sort((a, b) => b.count - a.count)
      .slice(0, 7);
  }, [filteredVideos, activeFilters]);

  if (!mounted || !user) return null;

  return (
    <div className="flex flex-col h-screen bg-slate-950 text-slate-50 font-sans selection:bg-amber-900 selection:text-white overflow-hidden">
      
      {/* TOP NAVIGATION BAR */}
      <header className="flex-shrink-0 h-14 border-b border-slate-800/80 bg-slate-950 flex items-center px-4 md:px-6 z-20">
        {/* Logo Area */}
        <div className="w-64 flex-shrink-0 flex items-center gap-3">
          {/* Contenedor del Logo (Lobo Dorado de Perfil) */}
          <div className="relative w-11 h-11 flex items-center justify-center flex-shrink-0">
            <img 
              src="/imagen.png" 
              alt="Vanguard BJJ Logo" 
              className="w-full h-full object-contain drop-shadow-[0_0_8px_rgba(234,179,8,0.25)]" 
            />
          </div>
          
          <div className="flex flex-col justify-center mt-0.5">
            <h1 className="font-bold text-sm tracking-widest uppercase text-slate-100 leading-none mb-1.5">
              Vanguard <span className="text-yellow-500">BJJ</span>
            </h1>
            <span className="text-[9px] font-bold text-slate-500 uppercase tracking-[0.2em] leading-none">
              Wolf Pack Project
            </span>
          </div>
        </div>

        {/* Search Bar */}
        <div className="flex-1 max-w-3xl px-4">
          <div className="relative group">
            <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
              <Search className="h-4 w-4 text-slate-500 group-focus-within:text-slate-300 transition-colors" />
            </div>
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && query.trim()) {
                  let val = query.trim().toLowerCase();
                  if (!val.startsWith("#")) {
                    val = "#" + val;
                  }
                  if (!activeFilters.includes(val)) {
                    setActiveFilters([...activeFilters, val]);
                  }
                  setQuery("");
                }
              }}
              placeholder="Buscar técnicas, instructores o tags (pulsa Enter para tag)..."
              className="w-full bg-slate-900/60 border border-slate-800/80 text-slate-200 text-xs rounded-sm pl-10 pr-4 py-2 focus:outline-none focus:ring-1 focus:ring-slate-600 focus:border-slate-600 transition-all placeholder:text-slate-600"
            />
          </div>
        </div>

        {/* Top Right User Info */}
        <div className="flex items-center justify-end flex-shrink-0 ml-auto gap-4">
          <button className="w-8 h-8 rounded-full bg-slate-900 border border-slate-700 flex items-center justify-center hover:bg-slate-800 transition-colors">
            <span className="text-xs font-bold text-slate-300 uppercase">{user.firstName?.[0] || "U"}</span>
          </button>
        </div>
      </header>

      <div className="flex flex-1 overflow-hidden relative">
        {/* Background texture simulation */}
        <div className="absolute inset-0 bg-gradient-to-br from-slate-900 to-slate-950 pointer-events-none" />

        {/* LEFT SIDEBAR */}
        <aside className="w-56 flex-shrink-0 border-r border-slate-800/60 bg-slate-950/80 backdrop-blur-sm z-10 flex flex-col justify-between hidden md:flex">
          {/* Nav Links */}
          <nav className="p-4 space-y-1">
            {[
              { id: 'inicio', label: 'Inicio' },
              { id: 'explorar', label: 'Explorar' },
              { id: 'biblioteca', label: 'Mi Biblioteca' },
            ].map((item) => (
              <button
                key={item.id}
                onClick={() => setActiveNav(item.id)}
                className={`w-full text-left px-3 py-2 text-sm rounded-sm transition-colors ${
                  activeNav === item.id 
                    ? 'text-slate-100 font-medium bg-slate-800/40' 
                    : 'text-slate-400 hover:text-slate-200 hover:bg-slate-900/50'
                }`}
              >
                {item.label}
              </button>
            ))}
          </nav>

          {/* Bottom User Profile Profile */}
          <div className="p-4 border-t border-slate-800/60 bg-slate-950">
            <div className="mb-4">
              <button 
                onClick={() => setShowProfileModal(true)}
                className="flex items-center gap-3 w-full text-left p-1.5 -ml-1.5 rounded-sm hover:bg-slate-900 transition-colors"
                title="Editar Perfil"
              >
                <div className="w-8 h-8 rounded-sm bg-slate-800 border border-slate-600 flex items-center justify-center flex-shrink-0">
                  <span className="text-xs font-bold text-slate-300 uppercase">{user.firstName?.[0] || "U"}</span>
                </div>
                <div className="flex-1 min-w-0">
                  <h4 className="text-xs font-bold text-slate-200 truncate capitalize">{user.firstName} {user.lastName}</h4>
                  <p className="text-[10px] font-semibold text-slate-500 uppercase tracking-wider">{user.belt}</p>
                </div>
              </button>
            </div>
            <button 
              onClick={() => {
                clearAuth();
                router.replace("/");
              }}
              className="flex items-center gap-2 text-xs text-slate-500 hover:text-slate-300 transition-colors uppercase tracking-widest font-semibold w-full"
            >
              <LogOut className="w-3.5 h-3.5" />
              Cerrar Sesión
            </button>
          </div>
        </aside>

        {/* MAIN CONTENT AREA */}
        <main className="flex-1 overflow-y-auto z-10 p-6 md:p-8">
          <div className="max-w-7xl mx-auto">
            
            {/* Header / Title */}
            <div className="mb-6">
              <h2 className="text-3xl font-bold text-slate-100 tracking-tight">Explorar Técnicas</h2>
              <p className="text-sm text-slate-400 mt-1 font-medium">Encuentra los mejores vídeos de Jiu-Jitsu Brasileño</p>
            </div>

            {/* Active Filters Zone */}
            {activeFilters.length > 0 && (
              <div className="flex flex-wrap items-center gap-2 mb-4 bg-slate-900/50 p-3 rounded-sm border border-slate-800/40">
                <span className="text-[10px] font-bold text-amber-500 uppercase tracking-widest mr-2">
                  Tags Activos:
                </span>
                {activeFilters.map((tag) => (
                  <button
                    key={tag}
                    onClick={() => setActiveFilters((prev) => prev.filter((t) => t !== tag))}
                    className="group flex items-center gap-1.5 px-2 py-1 rounded-sm border border-amber-500/30 bg-amber-500/10 hover:bg-amber-500/20 transition-colors"
                  >
                    <span className="text-xs font-semibold text-amber-500 group-hover:text-amber-400">{tag}</span>
                    <span className="text-[10px] text-amber-500/60 font-bold group-hover:text-amber-400">×</span>
                  </button>
                ))}
                <button
                  onClick={() => setActiveFilters([])}
                  className="ml-auto text-[10px] uppercase font-bold text-slate-500 hover:text-slate-300 transition-colors"
                >
                  Limpiar Tags
                </button>
              </div>
            )}

            {/* Suggestions Bar */}
            {SUGGESTIONS.length > 0 && (
              <div className="flex flex-wrap items-center gap-2 mb-8 bg-slate-900/30 p-3 rounded-sm border border-slate-800/40">
                <span className="text-[10px] font-bold text-slate-500 uppercase tracking-widest mr-2">
                  Sugerencias:
                </span>
                {SUGGESTIONS.map((sugg) => (
                  <button 
                    key={sugg.tag}
                    onClick={() => setActiveFilters((prev) => [...prev, sugg.tag])}
                    className="group flex items-center gap-1.5 px-2 py-1 rounded-sm border border-slate-800 hover:border-slate-600 bg-slate-950 transition-colors"
                  >
                    <span className="text-xs font-medium text-slate-300 group-hover:text-slate-100">{sugg.tag}</span>
                    <span className="text-[10px] text-slate-500 font-mono">{sugg.count}</span>
                  </button>
                ))}
                {query && (
                  <button 
                    onClick={() => setQuery("")}
                    className="group flex items-center ml-auto px-2 py-1 rounded-sm text-[10px] uppercase font-bold text-amber-500/80 hover:text-amber-500 hover:bg-amber-500/10 transition-colors"
                  >
                    Limpiar Búsqueda
                  </button>
                )}
              </div>
            )}

            {/* Results Counter & View Toggles */}
            <div className="flex items-center justify-between mb-4 pb-2 border-b border-slate-800/60">
              <h3 className="text-sm font-semibold text-slate-300">
                <span className="text-slate-100">{filteredVideos.length}</span> resultados
              </h3>
              <div className="flex items-center gap-2 text-slate-500">
                <button className="p-1 text-slate-200 bg-slate-800/50 transition-colors rounded-sm">
                  <Grid className="w-4 h-4" />
                </button>
                <button className="p-1 hover:text-slate-200 transition-colors rounded-sm">
                  <List className="w-4 h-4" />
                </button>
              </div>
            </div>

            {/* Video Grid */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-5">
              {isLoading 
                ? Array.from({ length: 8 }).map((_, i) => <SkeletonCard key={i} />)
                : filteredVideos.map(post => <VideoCard key={post.id} post={post} />)
              }
              {!isLoading && filteredVideos.length === 0 && (
                <div className="col-span-full py-12 text-center text-slate-500 border border-dashed border-slate-800 rounded-sm">
                  No se han encontrado vídeos con esa búsqueda.
                </div>
              )}
            </div>

          </div>
        </main>
      </div>

      <ProfileModal isOpen={showProfileModal} onClose={() => setShowProfileModal(false)} />
    </div>
  );
}
