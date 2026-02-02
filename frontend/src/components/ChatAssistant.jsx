import { useState, useEffect, useRef } from 'react'
import { MessageSquare, X, Send, Loader2, Bot, User, Trash2 } from 'lucide-react'
import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export default function ChatAssistant({ jobId, stage }) {
  const [isOpen, setIsOpen] = useState(false)
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [conversationId, setConversationId] = useState(null)
  const messagesEndRef = useRef(null)
  const inputRef = useRef(null)

  // Load conversation history when component mounts or jobId changes
  useEffect(() => {
    if (jobId && isOpen) {
      loadConversationHistory()
    }
  }, [jobId, isOpen])

  // Auto-scroll to bottom when new messages arrive
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  // Focus input when chat opens
  useEffect(() => {
    if (isOpen && inputRef.current) {
      setTimeout(() => inputRef.current?.focus(), 100)
    }
  }, [isOpen])

  const loadConversationHistory = async () => {
    if (!jobId) return

    try {
      const response = await axios.get(`${API_BASE_URL}/api/chat/history/${jobId}`)
      const history = response.data

      if (history.messages && history.messages.length > 0) {
        setMessages(history.messages)
        setConversationId(history.conversation_id)
      } else {
        setMessages([])
        setConversationId(null)
      }
    } catch (error) {
      console.error('Failed to load conversation history:', error)
      setMessages([])
    }
  }

  const sendMessage = async () => {
    if (!input.trim() || loading || !jobId) return

    const userMessage = input.trim()
    setInput('')
    setLoading(true)

    // Add user message to UI immediately
    const newUserMessage = {
      id: Date.now(),
      role: 'user',
      content: userMessage,
      created_at: new Date().toISOString(),
    }
    setMessages(prev => [...prev, newUserMessage])

    try {
      const response = await axios.post(`${API_BASE_URL}/api/chat/message`, {
        job_id: jobId,
        message: userMessage,
        conversation_id: conversationId,
      })

      const assistantMessage = {
        id: response.data.message_id || Date.now() + 1,
        role: 'assistant',
        content: response.data.message,
        sources: response.data.sources || [],
        created_at: new Date().toISOString(),
      }

      setMessages(prev => [...prev, assistantMessage])
      setConversationId(response.data.conversation_id)
    } catch (error) {
      console.error('Failed to send message:', error)
      const errorMessage = {
        id: Date.now() + 2,
        role: 'assistant',
        content: `Sorry, I encountered an error: ${error.response?.data?.detail || error.message}. Please try again.`,
        created_at: new Date().toISOString(),
      }
      setMessages(prev => [...prev, errorMessage])
    } finally {
      setLoading(false)
    }
  }

  const clearConversation = async () => {
    if (!jobId) return

    try {
      await axios.delete(`${API_BASE_URL}/api/chat/history/${jobId}`)
      setMessages([])
      setConversationId(null)
    } catch (error) {
      console.error('Failed to clear conversation:', error)
      alert('Failed to clear conversation. Please try again.')
    }
  }

  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      sendMessage()
    }
  }

  return (
    <>
      {/* Floating Chat Button */}
      {!isOpen && (
        <button
          onClick={() => setIsOpen(true)}
          className="fixed bottom-6 right-6 w-14 h-14 bg-gradient-to-r from-orange-600 to-amber-600 rounded-full shadow-lg hover:shadow-xl hover:scale-110 transition-all duration-300 flex items-center justify-center z-50 group"
          title="Open AI Assistant"
        >
          <MessageSquare className="w-6 h-6 text-white group-hover:rotate-12 transition-transform" />
          {messages.length > 0 && (
            <span className="absolute -top-1 -right-1 w-5 h-5 bg-red-500 rounded-full text-xs text-white flex items-center justify-center">
              {messages.length}
            </span>
          )}
        </button>
      )}

      {/* Chat Window */}
      {isOpen && (
        <div className="fixed bottom-6 right-6 w-[530px] h-[900px] max-w-[90vw] max-h-[90vh] bg-gray-900 border border-gray-800 rounded-2xl shadow-2xl flex flex-col z-50 overflow-hidden">
          {/* Header */}
          <div className="bg-gradient-to-r from-orange-600 to-amber-600 p-4 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Bot className="w-5 h-5 text-white" />
              <h3 className="text-white font-semibold">AI Assistant</h3>
            </div>
            <div className="flex items-center gap-2">
              {messages.length > 0 && (
                <button
                  onClick={clearConversation}
                  className="p-1.5 hover:bg-orange-700 rounded-lg transition-colors"
                  title="Clear conversation"
                >
                  <Trash2 className="w-4 h-4 text-white" />
                </button>
              )}
              <button
                onClick={() => setIsOpen(false)}
                className="p-1.5 hover:bg-orange-700 rounded-lg transition-colors"
                title="Close chat"
              >
                <X className="w-4 h-4 text-white" />
              </button>
            </div>
          </div>

          {/* Messages Area */}
          <div className="flex-1 overflow-y-auto p-4 space-y-4 bg-gray-900">
            {messages.length === 0 ? (
              <div className="flex flex-col items-center justify-center h-full text-center px-4">
                <Bot className="w-12 h-12 text-gray-600 mb-4" />
                <h4 className="text-white font-semibold mb-2">AI Data Assistant</h4>
                <p className="text-gray-400 text-sm mb-4">
                  Ask me anything about your dataset, schema, data quality issues, or processing results.
                </p>
                <div className="text-left space-y-2 text-xs text-gray-500">
                  <p>💡 Try asking:</p>
                  <ul className="list-disc list-inside space-y-1 ml-2">
                    <li>"What columns are in my dataset?"</li>
                    <li>"What data quality issues were found?"</li>
                    <li>"Show me processing statistics"</li>
                    <li>"What tables are in the warehouse?"</li>
                  </ul>
                </div>
              </div>
            ) : (
              messages.map((message) => (
                <div
                  key={message.id}
                  className={`flex gap-3 ${message.role === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  {message.role === 'assistant' && (
                    <div className="w-8 h-8 rounded-full bg-gradient-to-r from-orange-600 to-amber-600 flex items-center justify-center flex-shrink-0">
                      <Bot className="w-4 h-4 text-white" />
                    </div>
                  )}
                  <div
                    className={`max-w-[80%] rounded-lg p-3 ${
                      message.role === 'user'
                        ? 'bg-gradient-to-r from-orange-600 to-amber-600 text-white'
                        : 'bg-gray-800 text-gray-100 border border-gray-700'
                    }`}
                  >
                    <p className="text-sm whitespace-pre-wrap break-words">{message.content}</p>
                    {message.sources && message.sources.length > 0 && message.role === 'assistant' && (
                      <div className="mt-2 pt-2 border-t border-gray-700">
                        <p className="text-xs text-gray-400 mb-1">Sources:</p>
                        <div className="flex flex-wrap gap-1">
                          {message.sources.slice(0, 3).map((source, idx) => (
                            <span
                              key={idx}
                              className="text-xs px-2 py-0.5 bg-gray-700 rounded text-gray-300"
                            >
                              {source.type}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                  {message.role === 'user' && (
                    <div className="w-8 h-8 rounded-full bg-gray-700 flex items-center justify-center flex-shrink-0">
                      <User className="w-4 h-4 text-gray-300" />
                    </div>
                  )}
                </div>
              ))
            )}
            {loading && (
              <div className="flex gap-3 justify-start">
                <div className="w-8 h-8 rounded-full bg-gradient-to-r from-orange-600 to-amber-600 flex items-center justify-center">
                  <Bot className="w-4 h-4 text-white" />
                </div>
                <div className="bg-gray-800 border border-gray-700 rounded-lg p-3">
                  <Loader2 className="w-4 h-4 text-orange-500 animate-spin" />
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {/* Input Area */}
          <div className="p-4 border-t border-gray-800 bg-gray-900">
            <div className="flex gap-2">
              <input
                ref={inputRef}
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyPress={handleKeyPress}
                placeholder="Ask about your data..."
                disabled={loading || !jobId}
                className="flex-1 px-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-white placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-orange-500 disabled:opacity-50"
              />
              <button
                onClick={sendMessage}
                disabled={loading || !input.trim() || !jobId}
                className="px-4 py-2 bg-gradient-to-r from-orange-600 to-amber-600 text-white rounded-lg hover:from-orange-700 hover:to-amber-700 transition-all disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center"
              >
                {loading ? (
                  <Loader2 className="w-5 h-5 animate-spin" />
                ) : (
                  <Send className="w-5 h-5" />
                )}
              </button>
            </div>
            {!jobId && (
              <p className="text-xs text-gray-500 mt-2 text-center">
                Upload and process a file to start chatting
              </p>
            )}
          </div>
        </div>
      )}
    </>
  )
}

