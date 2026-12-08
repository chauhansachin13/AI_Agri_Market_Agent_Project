import { createContext, useCallback, useContext, useMemo, useRef, useState } from 'react';

import useHomePlace from '../hooks/useHomePlace.js';
import * as api from '../services/api.js';

const QueryContext = createContext(null);

const newSessionId = () =>
  `s_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`;

/**
 * What the conversation is about after an answer: the crop, the place and the
 * question it settled. Sent back with the next question, so "should I sell?"
 * after "onion price in Nashik" is about Nashik onions. A field the answer
 * left empty keeps its old value, so "which crop?" followed by "onion" still
 * knows the district that was asked about.
 */
export function nextTopic(previous, response) {
  if (!response) return previous;
  const next = { ...previous };
  for (const field of ['crop', 'state', 'district']) {
    if (response[field]) next[field] = response[field];
  }
  if (response.intent && response.answer_mode !== 'help') next.intent = response.intent;
  return next;
}

export function QueryProvider({ children }) {
  const [messages, setMessages] = useState([]);
  const [latest, setLatest] = useState(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState(null);
  const [about, setAbout] = useState({});
  // A ref as well as state: `ask` is created once, and must read the topic
  // the last answer left, not the one it was created with.
  const aboutRef = useRef({});
  const sessionId = useRef(newSessionId());
  // Where the farmer farms, read when a question is sent. The assistant uses
  // it only when the question names no place.
  const home = useHomePlace();
  const homeRef = useRef(home);
  homeRef.current = home;

  const remember = useCallback((value) => {
    aboutRef.current = value;
    setAbout(value);
  }, []);

  const ask = useCallback(async (text, options = {}) => {
    const trimmed = String(text || '').trim();
    if (!trimmed) return null;

    const askedAt = new Date().toISOString();
    setMessages((current) => [...current, { role: 'farmer', text: trimmed, at: askedAt }]);
    setPending(true);
    setError(null);

    const context = aboutRef.current;
    try {
      const response = await api.askAgent({
        query: trimmed,
        sessionId: sessionId.current,
        home: homeRef.current,
        ...(Object.keys(context).length ? { context } : {}),
        ...options,
      });
      remember(nextTopic(context, response));
      setLatest(response);
      setMessages((current) => [
        ...current,
        { role: 'agent', response, at: new Date().toISOString() },
      ]);
      return response;
    } catch (caught) {
      setError(caught.message);
      setMessages((current) => [
        ...current,
        { role: 'error', text: caught.message, at: new Date().toISOString() },
      ]);
      return null;
    } finally {
      setPending(false);
    }
  }, [remember]);

  /** Start the next question afresh, without the crop and place carried so far. */
  const forget = useCallback(() => remember({}), [remember]);

  const reset = useCallback(() => {
    setMessages([]);
    setLatest(null);
    setError(null);
    remember({});
    sessionId.current = newSessionId();
  }, [remember]);

  const value = useMemo(
    () => ({
      messages, latest, pending, error, about, ask, forget, reset,
      sessionId: sessionId.current,
    }),
    [messages, latest, pending, error, about, ask, forget, reset],
  );

  return <QueryContext.Provider value={value}>{children}</QueryContext.Provider>;
}

export function useQuery() {
  const context = useContext(QueryContext);
  if (!context) throw new Error('useQuery must be used inside a QueryProvider');
  return context;
}
