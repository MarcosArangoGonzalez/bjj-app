"use client";

import FeedPostCard from "@/components/feed/FeedPostCard";
import { FeedPost } from "@/components/feed/types";

export default function FeedList({ posts }: { posts: FeedPost[] }) {
  if (posts.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-24 text-center">
        <span className="text-6xl mb-4">🥋</span>
        <h3 className="text-xl font-bold text-white mb-2">No matches found</h3>
        <p className="text-slate-500 max-w-xs text-sm leading-relaxed">
          Try changing the search text or removing one of the selected tags.
        </p>
      </div>
    );
  }

  return (
    <>
      {posts.map((post) => (
        <FeedPostCard key={post.id} post={post} />
      ))}
    </>
  );
}
