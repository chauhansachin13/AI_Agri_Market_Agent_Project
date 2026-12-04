import { useState } from 'react';

import ChatBot from '../components/ChatBot.jsx';
import Icon from '../components/Icon.jsx';
import MandiCard from '../components/MandiCard.jsx';
import ReasoningPanel from '../components/ReasoningPanel.jsx';
import { useQuery } from '../context/QueryContext.jsx';

export default function ChatPage() {
  const { latest } = useQuery();
  // On a phone the agents' working is one tap away instead of a long panel
  // under every answer; on a wide screen it sits beside the chat.
  const [showWork, setShowWork] = useState(false);

  return (
    // On a wide screen the chat fills the window below the header, as a
    // messaging app does: the conversation scrolls, the box stays at the foot,
    // and the working beside it scrolls on its own.
    <div className="mx-auto grid max-w-7xl grid-cols-1 gap-6 px-4 py-8 lg:h-[calc(100dvh-4rem)] lg:grid-cols-[minmax(0,1fr)_300px] xl:grid-cols-[minmax(0,1fr)_380px] lg:px-6 lg:py-5">
      <div className="flex min-h-[70vh] flex-col lg:min-h-0">
        {/* Every other page has one; screen readers jump between pages by it. */}
        <h1 className="sr-only">Ask the mandi assistant · मंडी सहायक से पूछें</h1>
        <ChatBot />
      </div>

      <div className="space-y-4 lg:min-h-0 lg:overflow-y-auto lg:pr-1">
        {latest && (
          <button
            type="button"
            onClick={() => setShowWork((value) => !value)}
            aria-expanded={showWork}
            aria-controls="reasoning"
            className="btn-ghost w-full justify-between lg:hidden"
          >
            <span className="flex items-center gap-2">
              <Icon name="info" className="h-4 w-4" />
              <span lang="hi">जवाब कैसे निकला?</span>
              <span className="muted font-normal">How it was worked out</span>
            </span>
            <Icon name="chevronDown" className={`h-4 w-4 transition-transform ${showWork ? 'rotate-180' : ''}`} />
          </button>
        )}
        <div id="reasoning" className={showWork ? '' : 'hidden lg:block'}>
          <ReasoningPanel response={latest} />
        </div>

        {latest?.live_mandi_prices?.length > 0 && (
          <section>
            <h2 className="mb-2 text-sm font-semibold text-soil-600 dark:text-soil-300">
              Prices used in this answer
            </h2>
            <div className="space-y-3">
              {latest.live_mandi_prices.slice(0, 4).map((record, index) => (
                <MandiCard
                  key={`${record.market}-${record.arrival_date}-${index}`}
                  record={record}
                  trend={latest.trend_analysis?.direction}
                  best={index === 0}
                  index={index}
                />
              ))}
            </div>
          </section>
        )}

        {latest?.buyers?.length > 0 && (
          <section className="surface p-4">
            <h2 className="text-sm font-semibold text-soil-600 dark:text-soil-300">
              Buyers · खरीदार
            </h2>
            <ul className="mt-3 space-y-3">
              {latest.buyers.slice(0, 5).map((buyer) => (
                <li key={buyer.apmc_name} className="text-sm">
                  <p className="font-medium">{buyer.apmc_name}</p>
                  <p className="muted text-xs">{buyer.address}</p>
                  <p className="muted text-xs">
                    {buyer.trading_hours}
                    {buyer.contact ? ` · ${buyer.contact}` : ''}
                  </p>
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
    </div>
  );
}
