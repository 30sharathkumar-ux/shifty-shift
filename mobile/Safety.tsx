import React, { useState } from "react";
import { Button, Note, Field, Card, Review, Options } from "./ui";
import { api } from "./api";
export function Scan({ run }: any) {
  const [text, T] = useState(""),
    [result, R] = useState<any>();
  return (
    <Card title="ScamShield">
      <Note>
        Use fictional messages only. Remove all personal details and codes.
      </Note>
      <Field
        label="Message to check"
        multi
        value={text}
        set={(x) => {
          T(x);
          R(null);
        }}
      />
      <Button
        label="Try sample"
        soft
        on={() => {
          T("Pay ₹10 immediately to unblock your account");
          R(null);
        }}
      />
      <Button
        label="Check message"
        on={() => run(async () => R(await api("scan", { text })))}
      />
      {result && (
        <>
          {result.indicators.length ? (
            result.indicators.map((x: string) => <Note key={x}>• {x}</Note>)
          ) : (
            <Note>No matching warning signs.</Note>
          )}
          <Note>{result.guidance}</Note>
        </>
      )}
    </Card>
  );
}
export function Partner({ run }: any) {
  const [mode, M] = useState("Success"),
    [p, P] = useState<any>();
  const next: Record<string, string> = {
    requested: "Simulate partner approval",
    approved: "Simulate initiation",
    initiated: "Check mock result",
  };
  return (
    <Card title="Paytm · Demo simulation">
      <Note>
        Fictional ₹250 partner incentive. No live connection or money movement.
        This never changes your earnings.
      </Note>
      {p && (
        <Note>
          Demo simulation · {p.status} · {p.reference.slice(0, 8)}
        </Note>
      )}
      {p && next[p.status] ? (
        <Review
          label={next[p.status]}
          summary={next[p.status] + "?"}
          save={() =>
            run(async () =>
              P(
                await api("advance", { reference: p.reference, confirm: true }),
              ),
            )
          }
        />
      ) : (
        <>
          <Options items={["Success", "Failure"]} value={mode} set={M} />
          <Review
            label="Request demo incentive"
            summary={"Start ₹250 simulation · " + mode}
            save={() =>
              run(async () =>
                P(
                  await api("payout", {
                    fail: mode === "Failure",
                    confirm: true,
                  }),
                ),
              )
            }
          />
        </>
      )}
    </Card>
  );
}
