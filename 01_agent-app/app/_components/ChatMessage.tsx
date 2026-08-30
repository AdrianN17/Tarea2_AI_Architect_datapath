'use client'

import { useState } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import type { HistoryItem } from '../_lib/api-client'

interface ChatMessageProps {
  item: HistoryItem
}

function extractDocumentNames(contexts: string[]): string[] {
  const names = contexts
    .map((ctx) => ctx.match(/\[Documento:\s*([^\]]+)\]/)?.[1]?.trim())
    .filter((name): name is string => !!name)
  return [...new Set(names)]
}

export default function ChatMessage({ item }: ChatMessageProps) {
  const [sourcesOpen, setSourcesOpen] = useState(false)
  const sources = item.retrieved_contexts ? extractDocumentNames(item.retrieved_contexts) : []

  return (
    <div className="flex flex-col gap-2">
      {/* Pregunta del usuario */}
      <div className="flex justify-end">
        <div className="max-w-[75%] rounded-2xl rounded-tr-sm bg-zinc-100 px-4 py-2.5 text-sm text-zinc-900">
          {item.question}
        </div>
      </div>

      {/* Respuesta del agente */}
      <div className="flex justify-start">
        <div className="max-w-[75%] rounded-2xl rounded-tl-sm border border-zinc-200 bg-white px-4 py-2.5 text-sm text-zinc-800">
          {item.answer
            ? <div className="prose prose-sm prose-zinc max-w-none">
                <ReactMarkdown remarkPlugins={[remarkGfm]}>{item.answer}</ReactMarkdown>
              </div>
            : <p className="text-zinc-400">Pensando…</p>
          }

          {sources.length > 0 && (
            <div className="mt-2 border-t border-zinc-100 pt-2">
              <button
                onClick={() => setSourcesOpen((o) => !o)}
                className="flex items-center gap-1 text-xs text-zinc-400 hover:text-zinc-600 transition-colors"
              >
                <svg
                  xmlns="http://www.w3.org/2000/svg"
                  width="12"
                  height="12"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  className={`transition-transform ${sourcesOpen ? 'rotate-90' : ''}`}
                >
                  <polyline points="9 18 15 12 9 6" />
                </svg>
                {sources.length} {sources.length === 1 ? 'fuente' : 'fuentes'}
              </button>
              {sourcesOpen && (
                <ul className="mt-1.5 flex flex-col gap-1">
                  {sources.map((name) => (
                    <li key={name} className="flex items-center gap-1.5 text-xs text-zinc-500">
                      <svg xmlns="http://www.w3.org/2000/svg" width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z" />
                        <polyline points="14 2 14 8 20 8" />
                      </svg>
                      {name}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
