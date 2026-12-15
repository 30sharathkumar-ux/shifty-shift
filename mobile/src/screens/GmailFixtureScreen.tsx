import React, { useCallback, useEffect, useState } from "react";
import { Platform, SafeAreaView, ScrollView, StyleSheet, Text, View } from "react-native";
import { Auth0Client } from "@auth0/auth0-spa-js";

import { shiftShieldApi as api } from "../api/client";
import { PrimaryButton, SectionCard, StatusPill } from "../components/QuickPrimitives";
import { colors, spacing } from "../theme/tokens";
import type { ConnectionHealth, DataConnection, IngestionJob, TransactionCandidate } from "../types/api";

export const gmailFixtureWeb = Platform.OS === "web" && process.env.EXPO_PUBLIC_GMAIL_FIXTURE_WEB === "true";
let auth: Auth0Client | undefined;
let session: Promise<string | null> | undefined;

function identity() {
  if (!auth) {
    const domain = process.env.EXPO_PUBLIC_AUTH0_DOMAIN;
    const clientId = process.env.EXPO_PUBLIC_AUTH0_CLIENT_ID;
    const audience = process.env.EXPO_PUBLIC_AUTH0_AUDIENCE;
    if (!domain || !clientId || !audience) throw new Error("Missing staging identity configuration");
    auth = new Auth0Client({
      domain, clientId, authorizationParams: { audience, redirect_uri: window.location.origin + "/" },
    });
  }
  return auth;
}

async function loadSession() {
  const client = identity();
  const query = new URLSearchParams(window.location.search);
  if (query.has("state") && (query.has("code") || query.has("error"))) {
    try {
      await client.handleRedirectCallback();
    } finally {
      window.history.replaceState({}, "", window.location.pathname);
    }
  }
  if (!await client.isAuthenticated()) return null;
  const credential = await client.getTokenSilently();
  if (!credential) return null;
  const result = await api.exchangeProviderSession(credential);
  return result.access_token;
}

type InboxState = {
  connection: DataConnection | undefined;
  health: ConnectionHealth | undefined;
  jobs: IngestionJob[];
  pending: TransactionCandidate[];
};

const timestamp = (value: string) => new Date(value).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" });

export function GmailFixtureScreen() {
  const [token, setToken] = useState<string | null>(null);
  const [enabled, setEnabled] = useState<boolean | null>(null);
  const [state, setState] = useState<InboxState>();
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState("");
  const [disconnect, setDisconnect] = useState(false);

  useEffect(() => {
    let mounted = true;
    session ??= loadSession();
    session.then(async (current) => {
      const available = current ? await api.gmailAvailability(current) : null;
      if (mounted) {
        setToken(current);
        setEnabled(available?.enabled ?? null);
      }
    }).catch(() => {
      if (mounted) setFeedback("Staging sign-in failed. Start a new sign-in.");
    }).finally(() => {
      if (mounted) setLoading(false);
    });
    return () => { mounted = false; };
  }, []);

  const refresh = useCallback(async () => {
    if (!token || !enabled) return;
    const connections = (await api.listConnections(token, { limit: 100 })).filter(row => row.provider === "gmail");
    const connection = connections.find(row => row.status === "active") ?? connections[0];
    if (!connection) {
      setState({ connection, health: undefined, jobs: [], pending: [] });
      return;
    }
    const [health, jobs, pending] = await Promise.all([
      api.connectionHealth(token, connection.id),
      api.listJobs(token, connection.id),
      api.listCandidates(token, { connection_id: connection.id, review_state: "pending", limit: 100 }),
    ]);
    setState({ connection, health, jobs, pending });
  }, [enabled, token]);

  useEffect(() => {
    refresh().catch(() => setFeedback("Inbox unavailable. Refresh to try again."));
  }, [refresh]);

  const processing = state?.jobs.some(job => ["queued", "retry", "running"].includes(job.status));
  useEffect(() => {
    if (!processing || busy) return;
    const timer = setTimeout(() => {
      refresh().catch(() => setFeedback("Job status unavailable. Refresh to try again."));
    }, 2000);
    return () => clearTimeout(timer);
  }, [processing, state, busy, refresh]);

  async function run(action: () => Promise<unknown>, message = "") {
    if (busy) return;
    setBusy(true);
    setFeedback("");
    try {
      await action();
      setFeedback(message);
    } catch {
      setFeedback("The action could not finish. Check the connection status and try again.");
    } finally {
      try {
        await refresh();
      } catch {
        setFeedback("Inbox unavailable. Refresh to try again.");
      }
      setBusy(false);
    }
  }

  function connect() {
    if (!token) return;
    const tab = window.open("about:blank", "_blank");
    if (!tab) {
      setFeedback("Allow the Google authorization tab to open.");
      return;
    }
    tab.opener = null;
    void run(async () => {
      try {
        const { authorization_url } = await api.authorizeGmail(token);
        tab.location.replace(authorization_url);
      } catch (error) {
        tab.close();
        throw error;
      }
    }, "Complete the Google consent screen, then refresh here.");
  }

  const connection = state?.connection;
  const health = state?.health;
  const latest = state?.jobs[0];
  const failed = state?.jobs.find(job => job.status === "dead_letter");
  const ready = health?.status === "ready";
  const remotePending = health?.revocation_pending;

  return (
    <SafeAreaView style={styles.screen}>
      <ScrollView contentContainerStyle={styles.content}>
        <SectionCard>
          <Text style={styles.title}>ShiftShield Gmail inbox</Text>
          {loading && <Text style={styles.detail}>Checking staging sign-in…</Text>}
          {!loading && !token && <PrimaryButton label="Sign in to staging" onPress={() =>
            void run(() => identity().loginWithRedirect())} />}
          {enabled === false && <Text style={styles.detail}>Gmail access is disabled for this account.</Text>}
          {enabled && token && <>
            <Text style={styles.detail}>This inbox uses the dedicated Gmail fixture account.</Text>
            {health && <StatusPill label={health.status} tone={ready ? "success" : "warning"} />}
            {health && <Text style={styles.detail}>
              {health.last_synced_at ? "Last sync · " + timestamp(health.last_synced_at) : "Awaiting first sync"}
            </Text>}
            <View style={styles.actions}>
              {state && (!connection || connection.status === "revoked") && !remotePending && !busy &&
                <PrimaryButton label="Connect Gmail" onPress={connect} />}
              {ready && connection && !processing && !busy && <PrimaryButton label="Sync Gmail" onPress={() =>
                void run(() => api.syncConnection(token, connection.id, crypto.randomUUID(), "normal"))} />}
              <PrimaryButton label="Refresh" onPress={() => void run(async () => {})} />
              {connection?.status === "active" && !disconnect && !busy &&
                <PrimaryButton label="Disconnect" tone="danger" onPress={() => setDisconnect(true)} />}
              {connection && (disconnect || remotePending) && !busy &&
                <PrimaryButton label={remotePending ? "Retry Google revocation" : "Confirm disconnect"} tone="danger"
                  onPress={() => void run(async () => {
                    await api.revokeConnection(token, connection.id);
                    setDisconnect(false);
                  }, "Gmail disconnected.")} />}
            </View>
            {remotePending && <Text style={styles.error}>Local imports stopped. Google revocation is pending.</Text>}
            {latest && <Text style={styles.detail}>
              {latest.status.replace(/_/g, " ")} · Attempt {latest.attempts}/3 · {latest.processed} processed
            </Text>}
            {failed && <Text style={styles.error}>Sync failed · {failed.error_category?.replace(/_/g, " ")}</Text>}
          </>}
          {!!feedback && <Text accessibilityLiveRegion="polite" style={styles.detail}>{feedback}</Text>}
        </SectionCard>
        {token && state && state.pending.length > 0 && <SectionCard>
          <Text style={styles.heading}>Needs review</Text>
          {state.pending.map(candidate => <View style={styles.entry} key={candidate.id}>
            <Text style={styles.heading}>{candidate.category ?? "Payout receipt"} · ₹{candidate.amount}</Text>
            <Text style={styles.detail}>{timestamp(candidate.occurred_at)}</Text>
            <View style={styles.actions}>
              {ready && !busy && <PrimaryButton label="Confirm" onPress={() => void run(() =>
                api.reviewCandidate(token, candidate.id, { decision: "confirm", version: candidate.version, schema_version: 1 }),
              "Entry recorded.")} />}
              {!busy && <PrimaryButton label="Reject" onPress={() => void run(() =>
                api.reviewCandidate(token, candidate.id, { decision: "reject", version: candidate.version, schema_version: 1 }),
              "Entry rejected.")} />}
            </View>
          </View>)}
        </SectionCard>}
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.bg },
  content: { maxWidth: 640, width: "100%", alignSelf: "center", gap: spacing.md, padding: spacing.lg },
  title: { color: colors.navy, fontSize: 24, fontWeight: "800" },
  heading: { color: colors.navy, fontSize: 16, fontWeight: "700" },
  detail: { color: colors.textSecondary, fontSize: 14 },
  error: { color: colors.coral, fontSize: 14 },
  actions: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  entry: { gap: spacing.sm, paddingVertical: spacing.sm, borderTopWidth: 1, borderColor: colors.border },
});
