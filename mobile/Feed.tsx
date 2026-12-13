import React, { useState, useEffect } from "react";
import { Card, Note, Review, money } from "./ui";
import { api } from "./api";
type Feed = {
  enabled: boolean;
  revision: string | null;
  pending: {
    reference: string;
    day: string;
    source: string;
    amount: string;
    bonus: string;
    deduction: string;
  }[];
};
export function FeedCard({ run, refresh }: any) {
  const [feed, set] = useState<Feed>();
  useEffect(() => {
    api("feed")
      .then(set)
      .catch(() => {});
  }, []);
  if (!feed) return null;
  return (
    <Card title="Sample earnings connection">
      <Note>
        Demo only. Preview one fictional daily shift. No bank or Paytm account
        is accessed. Disconnecting preserves earlier imports.
      </Note>
      <Review
        label={feed.enabled ? "Disconnect sample feed" : "Connect sample feed"}
        summary={
          feed.enabled
            ? "Stop future previews?"
            : "Allow this app to read sample shift earnings?"
        }
        save={() =>
          run(async () =>
            set(
              await api("feed/permission", {
                enabled: !feed.enabled,
                confirm: true,
              }),
            ),
          )
        }
      />
      {feed.enabled && !feed.pending.length && (
        <Note>No new sample shifts.</Note>
      )}
      {feed.pending.map((e) => (
        <Note key={e.reference}>
          {e.source} · {e.day} · {money(e.amount)} base + {money(e.bonus)} bonus
          − {money(e.deduction)} fees · {e.reference}
        </Note>
      ))}
      {feed.revision && (
        <Review
          label="Review sample import"
          summary="Add this synthetic shift and its source to your demo ledger?"
          save={() =>
            run(async () => {
              await api("feed/accept", {
                confirm: true,
                revision: feed.revision,
              });
              set(await api("feed"));
              await refresh();
            })
          }
        />
      )}
    </Card>
  );
}
