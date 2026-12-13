import React, { useState } from "react";
import { Pressable, ScrollView, View, Text } from "react-native";
import { api } from "./api";
import {
  Button,
  Card,
  Note,
  Field,
  Pair,
  money,
  dateLabel,
  green,
  rust,
  styles,
} from "./ui";
type Day = {
  day: string;
  due: string;
  bills: string[];
  receipt: string;
  baseline: string;
  available: string;
};
type Series = {
  points: Day[];
  first_gap: string | null;
  minimum: string;
  reserve: string;
};
export function Timeline({ run }: any) {
  const [data, set] = useState<Series>(),
    [index, select] = useState(0),
    [q, change] = useState<Record<string, string>>({ drop: "35" });
  const point = data?.points[index];
  const max = Math.max(
    1,
    ...(data?.points.map((p) => Math.abs(Number(p.available))) || []),
  );
  return (
    <Card title="30-day cash flow">
      <Note>
        Hypothetical daily balances after reserve. Repeat your saved weekly
        estimate evenly for 30 days. Days off come first each week. A delay
        shifts all receipts, with no earlier payments assumed. Bills repeat as
        recorded.
      </Note>
      {Object.entries({
        drop: "Income drop (%)",
        days: "Days off each week (0–7)",
        payout_shift: "Delay all receipts by days",
        extra: "One-time expense (₹)",
        extra_on: "Expense day (1–30)",
        reserve: "Override reserve (₹)",
      }).map(([key, label]) => (
        <Field
          key={key}
          numeric
          label={label}
          value={q[key] || ""}
          set={(v) => {
            change({ ...q, [key]: v });
            set(undefined);
          }}
        />
      ))}
      <Button
        label="Compare 30 days"
        on={() =>
          run(async () => {
            const x = await api(
              "timeline",
              Object.fromEntries(Object.entries(q).filter(([, v]) => v)),
            );
            set(x);
            select(
              Math.max(
                0,
                x.points.findIndex((p: Day) => p.day === x.first_gap),
              ),
            );
          })
        }
      />
      {data && point && (
        <>
          <Pair
            label="First day below reserve"
            value={data.first_gap || "None"}
          />
          <Pair
            label="Lowest balance after reserve"
            value={money(data.minimum)}
          />
          <Note>
            Tap a bar to inspect a date. Bars below the line show a possible
            gap.
          </Note>
          <ScrollView horizontal>
            {data.points.map((p, i) => {
              const n = Number(p.available),
                h = Math.max(2, (72 * Math.abs(n)) / max);
              return (
                <Pressable
                  key={p.day}
                  accessibilityRole="button"
                  accessibilityLabel={p.day + " " + money(p.available)}
                  onPress={() => select(i)}
                  style={{
                    width: 35,
                    backgroundColor: index === i ? "#ddf6ec" : "white",
                    alignItems: "center",
                  }}
                >
                  <View style={{ height: 150, width: 24 }}>
                    <View
                      style={{
                        position: "absolute",
                        top: 75,
                        width: 24,
                        height: 1,
                        backgroundColor: "#637672",
                      }}
                    />
                    <View
                      style={{
                        position: "absolute",
                        top: n < 0 ? 76 : 75 - h,
                        width: 24,
                        height: h,
                        backgroundColor: n < 0 ? rust : green,
                        borderRadius: 3,
                      }}
                    />
                  </View>
                  <Note>{p.day.slice(-2)}</Note>
                </Pressable>
              );
            })}
          </ScrollView>
          <Text style={styles.title}>{dateLabel(point.day)}</Text>
          <Pair label="Projected receipts today" value={money(point.receipt)} />
          <Pair
            label={point.bills.join(", ") || "Bills"}
            value={money(point.due)}
          />
          <Pair
            label="Baseline → hypothetical"
            value={money(point.baseline) + " → " + money(point.available)}
          />
          <Note>
            Cash plus receipts to date, less bills, the extra expense from its
            chosen date and a reserve of {money(data.reserve)}. No ledger
            changes.
          </Note>
        </>
      )}
    </Card>
  );
}
