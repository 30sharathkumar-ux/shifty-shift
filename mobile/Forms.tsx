import { Recover } from "./Identity";
import { Receipt } from "./Receipt";
import { Briefing } from "./Briefing";
import React, { useState } from "react";
import { View, Text, Platform } from "react-native";
import * as Picker from "expo-document-picker";
import { File } from "expo-file-system";
import {
  Button,
  Pair,
  Note,
  Card,
  Row,
  Field,
  Review,
  Options,
  money,
  styles as s,
} from "./ui";
import { Budget } from "./Dashboard";
import { api } from "./api";

export function Welcome({ start }: any) {
  const [name, N] = useState(""),
    [source, S] = useState(""),
    [language, L] = useState("English"),
    [categories, C] = useState<string[]>([]);
  return (
    <>
      <Card title="Choose a sample worker">
        <Note>
          Explore a private copy of synthetic records. Each selection creates a
          new demo account.
        </Note>
        {[
          ["Ravi", "Delivery & rides · Income drop"],
          ["Meera", "Freelancer · Stable income"],
          ["Asha", "Home services · New history"],
        ].map(([demo, sub]) => (
          <View key={demo} style={s.row}>
            <Button
              label={demo}
              soft={demo !== "Ravi"}
              on={() => start({ demo })}
            />
            <Note>{sub}</Note>
          </View>
        ))}
      </Card>
      <Briefing />
      <Recover start={start} />
      <Card title="Or create a demo profile">
        <Note>
          Use fictional details only. Your name, work types and sources organise
          this local ledger. Bills and reserve can be set later in Plan.
        </Note>
        <Field label="Display name" value={name} set={N} />
        <Note>Copilot language</Note>
        <Options
          items={["English", "Kannada", "Hindi"]}
          value={language}
          set={L}
        />
        <Note>Select your work types</Note>
        <Row>
          {["Delivery", "Driver", "Freelancer", "Home service", "Other"].map(
            (x) => (
              <Button
                key={x}
                label={x}
                soft={!categories.includes(x)}
                on={() =>
                  C(
                    categories.includes(x)
                      ? categories.filter((y) => y !== x)
                      : [...categories, x],
                  )
                }
              />
            ),
          )}
        </Row>
        <Field
          label="Income sources, separated by commas"
          value={source}
          set={S}
        />
        <Review
          label="Review profile"
          summary={[name, language, ...categories, source].join(" · ")}
          save={() =>
            start({
              profile: {
                name,
                language,
                categories,
                sources: source.split(","),
              },
            })
          }
        />
      </Card>
    </>
  );
}
const labels: Record<string, string[]> = {
  income: ["Shift", "Client fee", "Other"],
  work: ["Fuel", "Charging", "Repairs", "Tools", "Data", "Materials", "Other"],
  household: ["Food", "Home", "Other"],
  bill: ["Rent", "EMI", "Utilities", "Other"],
};
export function Editor({ state, initial, save }: any) {
  const [kind, K] = useState<string>(initial.kind);
  const [v, V] = useState<Record<string, string>>({
    day: state.today,
    source: state.profile.sources[0],
    frequency: "once",
    ...initial,
  });
  const put = (key: string) => (x: string) => V({ ...v, [key]: x });
  const field = (key: string, label: string, numeric = false) => (
    <Field
      key={key}
      label={label}
      numeric={numeric}
      value={v[key] || ""}
      set={put(key)}
    />
  );
  const entry = {
    kind,
    label: v.label || (initial.fromAssistant ? "" : labels[kind][0]),
    amount: v.amount,
    day: v.day,
    ...(kind === "bill" ? { frequency: v.frequency } : {}),
    ...(kind === "income"
      ? {
          source: v.source,
          tips: v.tips || "0",
          bonus: v.bonus || "0",
          deduction: v.deduction || "0",
          reference: v.reference || null,
          payout: v.payout || null,
        }
      : {}),
  };
  return (
    <Card title="Record an entry">
      {initial.fromAssistant && (
        <Note>
          Check the draft. Select any missing source and category, then enter
          the date and amount.
        </Note>
      )}
      <Options
        items={Object.keys(labels)}
        value={kind}
        set={(x) => {
          K(x);
          put("label")("");
        }}
      />
      {kind === "income" && (
        <Options
          items={state.profile.sources}
          value={v.source}
          set={put("source")}
        />
      )}
      <Options items={labels[kind]} value={entry.label} set={put("label")} />
      {field("label", "Category or description")}
      {field(
        "amount",
        kind === "income" ? "Base earnings (₹)" : "Amount (₹)",
        true,
      )}
      {field("day", (kind === "bill" ? "Due date" : "Date") + " · YYYY-MM-DD")}
      {kind === "bill" && (
        <Options
          items={["once", "weekly", "monthly"]}
          value={v.frequency}
          set={put("frequency")}
        />
      )}
      {kind === "income" && (
        <>
          <Note>
            Leave extras blank if already included. Never enter the same
            deduction as a work cost.
          </Note>
          {["tips", "bonus", "deduction"].map((x) =>
            field(x, x + " (₹)", true),
          )}
          {field("reference", "Reference (optional)")}
          {field("payout", "Payout date · YYYY-MM-DD (optional)")}
        </>
      )}
      <Review
        summary={Object.entries(entry)
          .filter(([, x]) => x)
          .map(([k, x]) => k + " " + x)
          .join(" · ")}
        save={() => save("entry", { entry, scan: initial.scan })}
      />
    </Card>
  );
}

export function Ledger({ data, go, run, save, edit }: any) {
  const [name, N] = useState(""),
    [csv, C] = useState(""),
    [preview, P] = useState<any>();
  const {
    state,
    radar: { recent: t },
  } = data;
  return (
    <>
      <Card title="Income sources">
        <Note>
          Gross · {t.start} to {t.end}
        </Note>
        {state.profile.sources.map((x: string) => (
          <Pair key={x} label={x} value={money(t.sources[x] || 0)} />
        ))}
        <Row>
          <Button label="Add income" on={() => go("income")} />
          <Button label="Add expense" soft on={() => go("work")} />
        </Row>
        <Field label="New source" value={name} set={N} />
        <Review
          label="Add source"
          summary={"Add " + name}
          save={() => {
            save("source", { name });
            N("");
          }}
        />
      </Card>
      <Receipt run={run} edit={edit} />
      <Card title="Import earnings">
        {!state.consent ? (
          <Button soft label="Manage CSV access" on={() => go("Profile")} />
        ) : (
          <>
            <Note>
              Up to 250 rows, UTF-8, 100 KB. Use existing sources. Include
              unique references for identical shifts. Header and example below.
            </Note>
            <Button
              soft
              label="Choose CSV"
              on={() =>
                run(async () => {
                  const r = await Picker.getDocumentAsync({
                    type: "*/*",
                    copyToCacheDirectory: true,
                  });
                  if (r.canceled) return;
                  const a = r.assets[0];
                  if (
                    !a.name.toLowerCase().endsWith(".csv") ||
                    (a.size || 0) > 100000
                  )
                    throw Error("Choose a CSV under 100 KB");
                  const f = Platform.OS === "web" ? a.file! : new File(a.uri);
                  try {
                    C(await f.text());
                    P(null);
                  } finally {
                    if (Platform.OS !== "web" && f instanceof File) f.delete();
                  }
                })
              }
            />
            <Field
              label="CSV text"
              value={csv}
              multi
              set={(x) => {
                C(x);
                P(null);
              }}
              placeholder={
                "day,source,amount\n" +
                state.today +
                "," +
                state.profile.sources[0] +
                ",500"
              }
            />
            <Button
              label="Preview import"
              on={() =>
                run(async () => P(await api("preview", { csv_text: csv })))
              }
            />
            {preview && (
              <>
                <Note>
                  {preview.rows.length} new · {preview.duplicates} duplicates
                  skipped
                </Note>
                {preview.rows.map((e: any, i: number) => (
                  <Note key={i}>
                    {e.day} · {e.source} · {e.label} · {money(e.amount)} + tips{" "}
                    {money(e.tips)} + bonus {money(e.bonus)} −{" "}
                    {money(e.deduction)} · {e.reference}
                  </Note>
                ))}
                {preview.rows.length > 0 && (
                  <Button
                    label="Confirm import"
                    on={() => {
                      save("import", { csv_text: csv });
                      P(null);
                    }}
                  />
                )}
              </>
            )}
          </>
        )}
      </Card>
      <Card title="All records">
        {state.entries.map((e: any) => (
          <View key={e.id}>
            <Pair
              label={(e.source || e.kind) + " · " + e.label}
              value={money(e.amount)}
            />
            <Note>
              {e.day} · {e.origin} · {e.verification}{" "}
              {e.kind === "income"
                ? "· tips " +
                  money(e.tips) +
                  " + bonus " +
                  money(e.bonus) +
                  " − fees " +
                  money(e.deduction)
                : e.frequency}
            </Note>
          </View>
        ))}
      </Card>
    </>
  );
}
export function Planner({ data, save, go, run }: any) {
  const { state, plan } = data;
  const [v, V] = useState<Record<string, string>>({
      drop: "35",
      ...state.plan,
    }),
    [result, R] = useState<any>();
  const field = (key: string, label: string) => (
    <Field
      key={key}
      label={label}
      numeric
      value={v[key] || ""}
      set={(x) => {
        V({ ...v, [key]: x });
        R(null);
      }}
    />
  );
  return (
    <>
      <Card title="What if income changes?">
        <Note>
          Hypothetical · next 7 days. Apply the percentage drop first, then
          prorate by working days out of seven. Subtract fixed losses and
          delayed payouts down to zero.
        </Note>
        {field("drop", "Income drop (%)")}
        {field("days", "Days off (0–7)")}
        {field("fixed", "Additional income loss (₹)")}
        {field("delay", "Payout delayed beyond this week (₹)")}
        {field("extra", "Extra expenses this week (₹)")}
        {field("target", "Alternative reserve (₹)")}
        <Button
          label="Run scenario"
          on={() =>
            run(async () =>
              R(
                await api("scenario", {
                  drop: v.drop || 0,
                  days: v.days || 0,
                  fixed: v.fixed || 0,
                  delay: v.delay || 0,
                  extra: v.extra || 0,
                  reserve: v.target || null,
                }),
              ),
            )
          }
        />
        {result && (
          <>
            <Pair
              label="Baseline → hypothetical"
              value={
                money(result.baseline.safe) +
                " → " +
                money(result.hypothetical.safe)
              }
            />
            <Budget
              p={result.hypothetical}
              cash={state.plan.cash}
              reserve={result.reserve}
            />
            <Note>
              Includes extra expenses of {money(result.inputs.extra)}. Uses the
              saved plan.
            </Note>
          </>
        )}
      </Card>
      <Card title="Saved plan">
        <Budget p={plan} {...state.plan} />
        {plan.due.map((b: any, i: number) => (
          <Pair
            key={i}
            label={b.day + " · " + b.label}
            value={money(b.amount)}
          />
        ))}
        <Button soft label="Add commitment" on={() => go("bill")} />
        {field("cash", "Available cash now (₹)")}
        {field("expected", "Expected income over 7 days (₹)")}
        {field("reserve", "Emergency reserve (₹)")}
        <Review
          summary={
            "Cash " +
            v.cash +
            " · expected " +
            v.expected +
            " · reserve " +
            v.reserve
          }
          save={() =>
            save("plan", {
              cash: v.cash || null,
              expected: v.expected || null,
              reserve: v.reserve || 0,
            })
          }
        />
      </Card>
    </>
  );
}
