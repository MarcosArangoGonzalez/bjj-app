export interface MediaAttachment {
  type: "youtube";
  embedId: string;
  sourceUrl?: string;
}

export interface FeedPost {
  id: number;
  author: string;
  initials: string;
  timestamp: string;
  title: string;
  content: string;
  tags: string[];
  likes: number;
  comments: number;
  media: MediaAttachment[];
}
