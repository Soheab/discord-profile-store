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
      setNotice("Discord user token saved and verified.");
      await refreshAccount();
    },
  });

  const removeToken = useMutation({
    mutationFn: api.removeToken,
    onSuccess: async () => {
      setNotice("Discord user token removed.");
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
        description="Required to read and update your live Discord profile. Your token is encrypted at rest with AES-256-GCM and must belong to the same Discord account you signed in with."
      >
        <Text variant="body-sm/normal">
          Status:{" "}
          <strong>
            {data.token.configured ? `Configured (${data.token.validation_status ?? "unknown"})` : "Not configured"}
          </strong>
          {data.token.updated_at !== null && ` · Updated ${formatDate(data.token.updated_at)}`}
        </Text>

        {!data.token_operations_enabled ? (
          <InlineNotice
            type="warning"
            message="User token operations are currently disabled on this instance."
          />
        ) : (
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
                label={data.token.configured ? "Replace Discord user token" : "Discord user token"}
                type="password"
                autoComplete="off"
                placeholder="Paste your Discord user token"
                value={token}
                onChange={setToken}
              />
              <Checkbox
                label="I understand that automating a Discord user account may violate Discord's Terms of Service and I accept the risk."
                checked={acceptRisk}
                onChange={setAcceptRisk}
              />
              <Stack direction="horizontal" gap={8} wrap>
                <Button
                  type="submit"
                  text={data.token.configured ? "Update token" : "Save token"}
                  disabled={token.trim() === "" || !acceptRisk}
                  loading={saveToken.isPending}
                />
                {data.token.configured && (
                  <ConfirmButton
                    text="Remove token"
                    confirmText="Forget your stored Discord user token? Your saved snapshots will stay."
                    loading={removeToken.isPending}
                    onConfirm={() => {
                      setNotice(null);
                      removeToken.mutate();
                    }}
                  />
                )}
              </Stack>
              {saveToken.isError && <InlineNotice type="critical" message={errorMessage(saveToken.error)} />}
              {removeToken.isError && <InlineNotice type="critical" message={errorMessage(removeToken.error)} />}
            </Stack>
          </form>
        )}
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
