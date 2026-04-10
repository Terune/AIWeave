"use client";

import { useEffect, useRef, type ReactNode } from "react";

export function ChatContainer({ children }: { children: ReactNode }) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [children]);

  return (
    <div
      data-testid="chat-container"
      className="flex-1 overflow-y-auto px-4 py-6"
    >
      <div className="mx-auto max-w-3xl space-y-6">
        {children}
        <div ref={bottomRef} />
      </div>
    </div>
  );
}
