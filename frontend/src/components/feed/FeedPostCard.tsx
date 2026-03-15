"use client";

import { useState } from "react";
import { FeedPost, MediaAttachment } from "@/components/feed/types";

function YouTubeEmbed({ embedId }: { embedId: string }) {
  const watchUrl = `https://www.youtube.com/watch?v=${embedId}`;
  return (
    <div className="space-y-2">
      <div className="relative w-full aspect-video rounded-xl overflow-hidden bg-black">
        <iframe
          src={`https://www.youtube-nocookie.com/embed/${embedId}?rel=0&modestbranding=1`}
          title={`YouTube video ${embedId}`}
          loading="lazy"
          referrerPolicy="strict-origin-when-cross-origin"
          allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
          allowFullScreen
          className="absolute inset-0 w-full h-full"
        />
      </div>
      <a
        href={watchUrl}
        target="_blank"
        rel="noopener noreferrer"
        className="inline-flex text-xs text-slate-400 hover:text-indigo-300 transition-colors"
      >
        Open on YouTube
      </a>
    </div>
  );
}

function MediaBlock({ media }: { media: MediaAttachment }) {
  return <YouTubeEmbed embedId={media.embedId} />;
}

export default function FeedPostCard({ post }: { post: FeedPost }) {
  const [liked, setLiked] = useState(false);
  const [likeCount, setLikeCount] = useState(post.likes);

  function toggleLike() {
    setLiked((value) => !value);
    setLikeCount((count) => (liked ? count - 1 : count + 1));
  }

  return (
    <div className="bg-[#111] border border-white/5 rounded-2xl mb-6 overflow-hidden hover:border-white/10 transition-colors">
      <div className="flex items-center justify-between p-4 md:p-6 pb-4">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-full bg-slate-800 flex items-center justify-center text-slate-300 font-bold border border-white/5 shrink-0">
            {post.initials}
          </div>
          <div>
            <h4 className="font-bold text-sm text-white leading-tight">{post.author}</h4>
            <p className="text-xs text-slate-500">{post.timestamp}</p>
          </div>
        </div>
        <button className="text-slate-500 hover:text-white transition-colors px-2">•••</button>
      </div>

      <div className="px-4 md:px-6 pb-4">
        <h3 className="text-lg font-bold text-white mb-2">{post.title}</h3>
        {post.content && <p className="text-slate-200 leading-relaxed">{post.content}</p>}
        <div className="mt-3 flex flex-wrap gap-2">
          {post.tags.map((tag) => (
            <span
              key={`${post.id}-${tag}`}
              className="inline-block px-2 py-0.5 rounded bg-indigo-500/10 border border-indigo-500/20 text-indigo-400 text-xs font-bold tracking-wider"
            >
              #{tag}
            </span>
          ))}
        </div>
      </div>

      {post.media.length > 0 && (
        <div className="px-4 md:px-6 pb-4 flex flex-col gap-4">
          {post.media.map((media, index) => (
            <MediaBlock key={index} media={media} />
          ))}
        </div>
      )}

      <div className="flex items-center gap-6 px-4 md:px-6 py-4 border-t border-white/5 text-slate-400">
        <button
          onClick={toggleLike}
          className={`flex items-center gap-2 transition-colors text-sm font-medium ${
            liked ? "text-rose-400" : "hover:text-rose-400"
          }`}
        >
          {liked ? "❤️" : "🤍"} {likeCount}
        </button>
        <button className="flex items-center gap-2 hover:text-indigo-400 transition-colors text-sm font-medium">
          💬 {post.comments}
        </button>
        <button className="flex items-center gap-2 hover:text-indigo-400 transition-colors text-sm font-medium ml-auto">
          📤 Share
        </button>
      </div>
    </div>
  );
}
