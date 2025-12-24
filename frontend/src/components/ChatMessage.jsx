import React from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import rehypeRaw from "rehype-raw";
import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { oneDark, oneLight } from "react-syntax-highlighter/dist/esm/styles/prism";
import { UserIcon, BotIcon } from "./Icons";

export default function ChatMessage({ role, content, payload, isStreaming, darkMode = true }) {
  const isUser = role === "user";

  return (
    <div className={`py-6 -mx-4 px-4 rounded-lg mb-2 ${
      isUser 
        ? "bg-transparent" 
        : darkMode ? "bg-[#444654]" : "bg-gray-100"
    }`}>
      <div className="max-w-3xl mx-auto flex gap-4">
        {/* Avatar */}
        <div className="flex-shrink-0">
          {isUser ? (
            <div className="w-8 h-8 bg-gradient-to-br from-indigo-500 to-purple-600 rounded-full flex items-center justify-center">
              <UserIcon className="w-5 h-5 text-white" />
            </div>
          ) : (
            <div className="w-8 h-8 bg-[#10a37f] rounded-full flex items-center justify-center">
              <BotIcon className="w-5 h-5 text-white" />
            </div>
          )}
        </div>

        {/* Content */}
        <div className="flex-1 min-w-0">
          {/* Role Label */}
          <div className={`font-semibold text-sm mb-1 ${
            isUser 
              ? darkMode ? "text-gray-200" : "text-gray-800" 
              : "text-[#10a37f]"
          }`}>
            {isUser ? "You" : "Per4mance Guru"}
          </div>

          {/* Message Content */}
          <div className={`prose max-w-none ${isStreaming ? "typing-cursor" : ""} ${darkMode ? 'prose-invert' : ''}`}>
            <ReactMarkdown
              remarkPlugins={[remarkGfm]}
              rehypePlugins={[rehypeRaw]}
              components={{
                h1: ({ ...props }) => (
                  <h1 className={`text-xl font-semibold mb-3 mt-4 border-b pb-2 ${
                    darkMode ? 'text-white border-gray-600' : 'text-gray-900 border-gray-300'
                  }`} {...props} />
                ),
                h2: ({ ...props }) => (
                  <h2 className={`text-lg font-semibold mb-2 mt-4 ${darkMode ? 'text-gray-100' : 'text-gray-800'}`} {...props} />
                ),
                h3: ({ ...props }) => (
                  <h3 className={`text-md font-semibold mb-2 mt-3 ${darkMode ? 'text-gray-200' : 'text-gray-700'}`} {...props} />
                ),
                p: ({ ...props }) => (
                  <p className={`text-[15px] leading-relaxed mb-3 ${darkMode ? 'text-gray-200' : 'text-gray-700'}`} {...props} />
                ),
                ul: ({ ...props }) => (
                  <ul className={`list-disc list-inside space-y-1 mb-3 ml-2 ${darkMode ? 'text-gray-200' : 'text-gray-700'}`} {...props} />
                ),
                ol: ({ ...props }) => (
                  <ol className={`list-decimal list-inside space-y-1 mb-3 ml-2 ${darkMode ? 'text-gray-200' : 'text-gray-700'}`} {...props} />
                ),
                li: ({ ...props }) => (
                  <li className={`text-[15px] ${darkMode ? 'text-gray-200' : 'text-gray-700'}`} {...props} />
                ),
                blockquote: ({ ...props }) => (
                  <blockquote className={`border-l-4 border-[#10a37f] bg-[#10a37f]/10 px-4 py-2 rounded-r-lg my-3 ${
                    darkMode ? 'text-gray-200' : 'text-gray-700'
                  }`} {...props} />
                ),
                code({ inline, className, children, ...props }) {
                  const match = /language-(\w+)/.exec(className || "");
                  return !inline ? (
                    <div className="relative my-4">
                      {match && (
                        <div className={`absolute top-0 left-0 right-0 text-xs px-4 py-2 rounded-t-lg flex justify-between items-center ${
                          darkMode ? 'bg-[#2d2d2d] text-gray-400' : 'bg-gray-200 text-gray-600'
                        }`}>
                          <span>{match[1]}</span>
                          <button 
                            onClick={() => navigator.clipboard.writeText(String(children))}
                            className={`transition-colors ${darkMode ? 'hover:text-white' : 'hover:text-gray-900'}`}
                          >
                            Copy code
                          </button>
                        </div>
                      )}
                      <SyntaxHighlighter
                        style={darkMode ? oneDark : oneLight}
                        language={match ? match[1] : "text"}
                        PreTag="div"
                        className={`rounded-lg text-sm ${match ? "!mt-0 !pt-10" : ""}`}
                        {...props}
                      >
                        {String(children).replace(/\n$/, "")}
                      </SyntaxHighlighter>
                    </div>
                  ) : (
                    <code className={`px-1.5 py-0.5 rounded text-[14px] ${
                      darkMode ? 'bg-[#565869] text-gray-100' : 'bg-gray-200 text-gray-800'
                    }`} {...props}>
                      {children}
                    </code>
                  );
                },
                table: ({ ...props }) => (
                  <div className={`overflow-x-auto my-4 rounded-lg border ${
                    darkMode ? 'border-[#565869]' : 'border-gray-300'
                  }`}>
                    <table
                      className="min-w-full text-sm text-left border-collapse"
                      {...props}
                    />
                  </div>
                ),
                thead: ({ ...props }) => (
                  <thead className={`font-semibold ${
                    darkMode ? 'bg-[#40414f] text-gray-200' : 'bg-gray-100 text-gray-800'
                  }`} {...props} />
                ),
                th: ({ ...props }) => (
                  <th className={`border-b px-4 py-3 whitespace-nowrap ${
                    darkMode ? 'border-[#565869]' : 'border-gray-300'
                  }`} {...props} />
                ),
                td: ({ ...props }) => (
                  <td className={`border-b px-4 py-3 whitespace-nowrap ${
                    darkMode ? 'border-[#565869] text-gray-300' : 'border-gray-200 text-gray-700'
                  }`} {...props} />
                ),
                strong: ({ ...props }) => (
                  <strong className={`font-semibold ${darkMode ? 'text-white' : 'text-gray-900'}`} {...props} />
                ),
                em: ({ ...props }) => (
                  <em className={`italic ${darkMode ? 'text-gray-300' : 'text-gray-600'}`} {...props} />
                ),
                a: ({ ...props }) => (
                  <a className="text-[#10a37f] hover:underline" {...props} />
                ),
              }}
            >
              {content}
            </ReactMarkdown>
          </div>
        </div>
      </div>
    </div>
  );
}
