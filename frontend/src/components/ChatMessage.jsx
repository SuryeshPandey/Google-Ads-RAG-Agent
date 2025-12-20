import React from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import rehypeRaw from "rehype-raw";
import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { oneDark } from "react-syntax-highlighter/dist/esm/styles/prism";

// Utility: Format timestamps like ChatGPT
function formatTime(date = new Date()) {
  return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

export default function ChatMessage({ role, content, timestamp }) {
  const isUser = role === "user";

  return (
    <div
      className={`w-full flex ${
        isUser ? "justify-end" : "justify-start"
      } mb-6`}
    >
      <div
        className={`
          relative
          rounded-2xl
          px-4
          py-3
          shadow-sm
          transition-all
          duration-150
          ${
            isUser
              ? "bg-[#007AFF] text-white rounded-br-none max-w-[70%]"
              : "bg-white border border-gray-200 text-gray-900 rounded-bl-none w-full max-w-full"
          }
        `}
      >
        {/* Timestamp */}
        <div
          className={`text-[11px] mb-1 ${
            isUser ? "text-blue-100" : "text-gray-400"
          }`}
        >
          {timestamp ? formatTime(timestamp) : ""}
        </div>

        {/* Markdown content */}
        <ReactMarkdown
          remarkPlugins={[remarkGfm]}
          rehypePlugins={[rehypeRaw]}
          components={{
            h1: ({ ...props }) => (
              <h1 className="text-xl font-semibold mb-3 mt-3 border-b border-gray-200 pb-1" {...props} />
            ),
            h2: ({ ...props }) => (
              <h2 className="text-lg font-semibold mb-2 mt-3 text-gray-800" {...props} />
            ),
            h3: ({ ...props }) => (
              <h3 className="text-md font-semibold mb-1 mt-3 text-gray-700" {...props} />
            ),
            p: ({ ...props }) => (
              <p className="text-[15px] leading-relaxed mb-3" {...props} />
            ),
            ul: ({ ...props }) => (
              <ul className="list-disc list-inside space-y-1 mb-3 ml-2" {...props} />
            ),
            ol: ({ ...props }) => (
              <ol className="list-decimal list-inside space-y-1 mb-3 ml-2" {...props} />
            ),
            li: ({ ...props }) => (
              <li className="text-[15px]" {...props} />
            ),
            blockquote: ({ ...props }) => (
              <blockquote className="border-l-4 border-blue-500 bg-blue-50/60 text-gray-800 italic px-3 py-2 rounded-md my-3" {...props} />
            ),
            code({ inline, className, children, ...props }) {
              const match = /language-(\w+)/.exec(className || "");
              return !inline ? (
                <SyntaxHighlighter
                  style={oneDark}
                  language={match ? match[1] : "text"}
                  PreTag="div"
                  className="rounded-lg my-3 text-sm"
                  {...props}
                >
                  {String(children).replace(/\n$/, "")}
                </SyntaxHighlighter>
              ) : (
                <code className="bg-gray-100 text-gray-800 px-1 py-0.5 rounded text-[14px]" {...props}>
                  {children}
                </code>
              );
            },

            /* 🔥 KEY FIX: Wide, scrollable tables */
            table: ({ ...props }) => (
              <div className="overflow-x-auto my-4 -mx-4">
                <table
                  className="min-w-[900px] border border-gray-300 text-sm text-left border-collapse rounded-md"
                  {...props}
                />
              </div>
            ),
            thead: ({ ...props }) => (
              <thead className="bg-gray-100 font-semibold text-gray-800" {...props} />
            ),
            th: ({ ...props }) => (
              <th className="border border-gray-300 px-3 py-2 whitespace-nowrap" {...props} />
            ),
            td: ({ ...props }) => (
              <td className="border border-gray-300 px-3 py-2 whitespace-nowrap" {...props} />
            ),
            strong: ({ ...props }) => (
              <strong className="font-semibold text-gray-900" {...props} />
            ),
            em: ({ ...props }) => (
              <em className="italic text-gray-700" {...props} />
            ),
          }}
        >
          {content}
        </ReactMarkdown>
      </div>
    </div>
  );
}
