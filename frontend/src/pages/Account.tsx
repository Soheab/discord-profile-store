import { Button, Checkbox, InlineNotice, Stack, Text, TextInput } from "@discord-mana/components";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router";

import { api, appPath, errorMessage } from "../api/client.ts";
import { keys, useInvalidateProfiles } from "../api/hooks.ts";
import { DeleteAccountSection } from "../components/DeleteAccountSection.tsx";
import { ConfirmButton, ErrorNotice, Loading, Page, Section, formatDate } from "../components/ui.tsx";

export function AccountPage() {
  const client = useQueryClient();
  const navigate = useNavigate();
  const invalidateProfiles = useInvalidateProfiles();
  const account = useQuery({ queryKey: keys.account, queryFn: api.account });

  const [token, setToken] = useState("");
  const [acceptRisk, setAcceptRisk] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);

  const refreshAccount = async () => {
    await Promise.all([
      client.invalidateQueries({ queryKey: keys.account }),
      invalidateProfiles(),
    ]);
  };

  const saveToken = useMutation({
    mutationFn: () => api.setToken(token.trim(), acceptRisk),
    onSuccess: async () => {
      setToken("");
      setAcceptRisk(false);
      setEditing(false);
      setNotice("Token saved. Discord accepted it.");
      await refreshAccount();
    },
  });

  const removeToken = useMutation({
    mutationFn: api.removeToken,
    onSuccess: async () => {
      setNotice("Token removed.");
      setEditing(false);
      await refreshAccount();
    },
  });

  const [revokingId, setRevokingId] = useState<number | null>(null);

  const revokeSession = useMutation({
    mutationFn: (sessionId: number) => api.revokeSession(sessionId),
    onMutate: (sessionId) => {
      setRevokingId(sessionId);
    },
    onSuccess: async (_data, sessionId) => {
      const wasCurrent = account.data?.sessions.some((s) => s.id === sessionId && s.current) === true;
      if (wasCurrent) {
        client.clear();
        await navigate("/", { replace: true });
      } else {
        await client.invalidateQueries({ queryKey: keys.account });
      }
    },
    onSettled: () => {
      setRevokingId(null);
    },
  });

  const logout = useMutation({
    mutationFn: api.logout,
    onSuccess: async () => {
      client.clear();
      await navigate("/", { replace: true });
    },
  });

  const logoutAll = useMutation({
    mutationFn: api.logoutAll,
    onSuccess: async () => {
      client.clear();
      await navigate("/", { replace: true });
    },
  });

  if (account.isPending) {
    return <Loading />;
  }
  if (account.isError) {
    return <ErrorNotice error={account.error} onRetry={() => void account.refetch()} />;
  }

  const data = account.data;

  return (
    <Page title="Account">
      {notice !== null && <InlineNotice type="success" message={notice} />}

      <Section
        title="Discord user token"
        description={
          <>
            We use this to read and change your live Discord profile. It has to belong to the account you signed in
            with, and it&apos;s stored encrypted (<a href="https://en.wikipedia.org/wiki/Galois/Counter_Mode" target="_blank" rel="noreferrer">AES-256-GCM</a>).
          </>
        }
      >
        {(() => {
          const status = data.token.validation_status ?? "unknown";
          const configured = data.token.configured;
          const label = !configured
            ? "Not set"
            : ({ valid: "Working", invalid: "Rejected by Discord", undecryptable: "Can't be read" } as Record<string, string>)[status] ?? "Not checked yet";
          const tone = !configured ? "muted" : status === "valid" ? "ok" : status === "unknown" ? "muted" : "bad";
          const hint = !configured
            ? "Add a token to load and update your live profile."
            : status === "invalid"
              ? "Discord no longer accepts this token. You probably logged out or changed your password. Paste a fresh one."
              : status === "undecryptable"
                ? "The stored token can't be decrypted anymore. Paste it again."
                : null;
          return (
            <div className="token-status">
              <div className="token-status-info">
                <Text variant="body-sm/semibold">
                  <span className={`token-dot token-dot-${tone}`} aria-hidden="true" />
                  {label}
                </Text>
                <Text variant="body-xs/normal" color="text-muted">
                  {data.token.updated_at !== null ? `Saved ${formatDate(data.token.updated_at)}` : "No token saved"}
                </Text>
                {hint !== null && <Text variant="body-xs/normal" color="text-muted">{hint}</Text>}
              </div>
              {configured && data.token_operations_enabled && !editing && (
                <Stack direction="horizontal" gap={8} wrap>
                  <Button
                    size="sm"
                    variant="secondary"
                    text="Replace"
                    onClick={() => {
                      setNotice(null);
                      setEditing(true);
                    }}
                  />
                  <ConfirmButton
                    text="Remove"
                    confirmText="Delete your stored token? Your saved snapshots stay."
                    loading={removeToken.isPending}
                    onConfirm={() => {
                      setNotice(null);
                      removeToken.mutate();
                    }}
                  />
                </Stack>
              )}
            </div>
          );
        })()}

        {!data.token_operations_enabled ? (
          <InlineNotice type="warning" message="Token changes are turned off on this instance right now." />
        ) : (
          (editing || !data.token.configured) && (
            <form
              onSubmit={(event) => {
                event.preventDefault();
                if (token.trim() !== "" && acceptRisk) {
                  setNotice(null);
                  saveToken.mutate();
                }
              }}
            >
              <Stack gap={12}>
                <TextInput
                  label={data.token.configured ? "New token" : "Token"}
                  type="password"
                  autoComplete="off"
                  placeholder="Paste your token here"
                  value={token}
                  onChange={setToken}
                />
                <Checkbox
                  label="I know that automating a user account is against Discord's Terms of Service and could get it banned."
                  checked={acceptRisk}
                  onChange={setAcceptRisk}
                />
                <Stack direction="horizontal" gap={8} wrap>
                  <Button
                    type="submit"
                    text={data.token.configured ? "Save new token" : "Save token"}
                    disabled={token.trim() === "" || !acceptRisk}
                    loading={saveToken.isPending}
                  />
                  {data.token.configured && (
                    <Button
                      variant="secondary"
                      text="Cancel"
                      onClick={() => {
                        setEditing(false);
                        setToken("");
                        setAcceptRisk(false);
                        saveToken.reset();
                      }}
                    />
                  )}
                </Stack>
              </Stack>
            </form>
          )
        )}
        {saveToken.isError && <InlineNotice type="critical" message={errorMessage(saveToken.error)} />}
        {removeToken.isError && <InlineNotice type="critical" message={errorMessage(removeToken.error)} />}
      </Section>

      <Section collapsible title="Active sessions">
        <ul className="session-list">
          {data.sessions.map((item) => (
            <li key={item.id} className="session-row">
              <div>
                <Text variant="body-sm/semibold">
                  Session #{item.id} {item.current && <span className="tag-pill">Current</span>}
                </Text>
                <Text variant="body-xs/normal" color="text-muted">
                  Created {formatDate(item.created_at)} · Last used {formatDate(item.last_used_at)} · Expires{" "}
                  {formatDate(item.expires_at)}
                </Text>
              </div>
              {!item.current && (
                <Button
                  size="sm"
                  variant="critical-secondary"
                  text="Revoke"
                  loading={revokingId === item.id}
                  onClick={() => revokeSession.mutate(item.id)}
                />
              )}
            </li>
          ))}
        </ul>
        <Stack direction="horizontal" gap={8} wrap>
          <Button
            variant="secondary"
            text="Log out this session"
            loading={logout.isPending}
            onClick={() => logout.mutate()}
          />
          <Button
            variant="critical-secondary"
            text="Log out all sessions"
            loading={logoutAll.isPending}
            onClick={() => logoutAll.mutate()}
          />
        </Stack>
        {revokeSession.isError && <InlineNotice type="critical" message={errorMessage(revokeSession.error)} />}
        {logout.isError && <InlineNotice type="critical" message={errorMessage(logout.error)} />}
        {logoutAll.isError && <InlineNotice type="critical" message={errorMessage(logoutAll.error)} />}
      </Section>

      <Section
        collapsible title="Export your data"
        description="Download a JSON copy of your account record and saved snapshots (excluding secrets, sessions and raw image bytes)."
      >
        <div>
          <a className="link-button link-button-secondary" href={appPath("/api/account/export")} download="profile-store-account.json">
            Download account export
          </a>
        </div>
      </Section>

      <DeleteAccountSection />
    </Page>
  );
}
