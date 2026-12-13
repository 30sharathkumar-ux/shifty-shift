import React, { useEffect, useState } from "react";
import { api } from "./api";
import { Card, Note, Options, Review } from "./ui";
type Inbox = {
  cadence: string;
  items: { day: string; slot: string; lines: string[] }[];
};
export function Briefings({ run, settings = false }: any) {
  const [data, set] = useState<Inbox>(),
    [choice, select] = useState("");
  useEffect(() => {
    let active = true;
    const load = () =>
      api("briefings")
        .then((x) => {
          if (active) set(x);
        })
        .catch(() => {});
    load();
    const id = setInterval(load, 60000);
    return () => {
      active = false;
      clearInterval(id);
    };
  }, []);
  if (!data || (!settings && data.cadence === "off")) return null;
  return (
    <Card title={settings ? "Automated briefings" : "Briefing inbox"}>
      {settings ? (
        <>
          <Note>
            In-app only · 7 am IST daily, twice adds 7 pm, weekly on Sunday.
            Turning off erases saved briefings.
          </Note>
          <Options
            items={["off", "daily", "twice", "weekly"]}
            value={choice || data.cadence}
            set={select}
          />
          {choice && choice !== data.cadence && (
            <Review
              summary={"Set briefings to " + choice + "?"}
              save={() =>
                run(async () => {
                  await api("briefings", { cadence: choice, confirm: true });
                  set(await api("briefings"));
                  select("");
                })
              }
            />
          )}
        </>
      ) : (
        <>
          {!data.items.length && (
            <Note>Waiting for the next scheduled check.</Note>
          )}
          {data.items.map((b) => (
            <React.Fragment key={b.day + b.slot}>
              <Note>
                {b.day} · {b.slot} snapshot
              </Note>
              {b.lines.map((x) => (
                <Note key={x}>{x}</Note>
              ))}
            </React.Fragment>
          ))}
        </>
      )}
    </Card>
  );
}
