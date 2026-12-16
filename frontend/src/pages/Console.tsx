import { Button, InlineNotice, Stack, Text, TextInput } from "@discord-mana/components";
import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";

import { api, errorMessage } from "../api/client.ts";
import { useSession } from "../api/hooks.ts";
import { Page, Section } from "../components/ui.tsx";

const EXAMPLES = [
  { label: "Current user", endpoint: "/users/@me", query: "" },
  { label: "Badges", endpoint: "/users/@me/badges", query: "" },
  { label: "Collectibles", endpoint: "/users/@me/collectibles-purchases", query: "" },
];

export function ConsolePage() {
  const session = useSession();
  const [endpoint, setEndpoint] = useState("/users/@me");
  const [query, setQuery] = useState("");

  const run = useMutation({
    mutationFn: () =>
      api.console(query.trim() === "" ? { endpoint: endpoint.trim() } : { endpoint: endpoint.trim(), query: query.trim() }),
  });

  if (session.data?.features.api_console !== true) {
    return (
      <Page title="API console">
        <InlineNotice type="warning" message="The API console is not enabled on this instance." />
      </Page>
    );
  }

  if (session.data.discord_connected !== true) {
    return (
      <Page title="API console">
        <InlineNotice
          type="info"
          message={
            <>
              Connect your Discord account on the <Link to="/account">Account</Link> page to use the API console.
            </>
          }
        />
      </Page>
    );
  }

  return (
    <Page title="API console">
      <Section
        title="Read-only Discord GET request"
        description="Send a GET request to the Discord API as your connected account. Credential endpoints are blocked and secret-looking JSON keys are redacted."
      >
        <Stack direction="horizontal" gap={8} wrap>
          {EXAMPLES.map((example) => (
            <Button
              key={example.endpoint}
              variant="secondary"
              size="xs"
              text={example.label}
              onClick={() => {
                setEndpoint(example.endpoint);
                setQuery(example.query);
              }}
            />
          ))}
        </Stack>

        <form
          onSubmit={(event) => {
            event.preventDefault();
            if (endpoint.trim() !== "") {
              run.mutate();
            }
          }}
        >
          <Stack gap={12}>
            <TextInput
              label="Endpoint (GET only)"
              placeholder="/users/@me"
              maxLength={512}
              value={endpoint}
              onChange={setEndpoint}
            />
            <TextInput
              label="Query string (optional)"
              placeholder="key=value&other=1"
              maxLength={2048}
              value={query}
              onChange={setQuery}
            />
            <div>
              <Button
                type="submit"
                text="Send GET"
                disabled={endpoint.trim() === ""}
                loading={run.isPending}
              />
            </div>
          </Stack>
        </form>

        {run.isError && <InlineNotice type="critical" message={errorMessage(run.error)} />}
      </Section>

      {run.data !== undefined && (
        <Section
          title={`Response · HTTP ${run.data.status}`}
          description={
            run.data.rate_limit_remaining !== null
              ? `Rate limit remaining: ${run.data.rate_limit_remaining}${run.data.rate_limit_reset === null ? "" : ` (resets in ${run.data.rate_limit_reset}s)`}`
              : undefined
          }
        >
          <Text variant="body-xs/normal" color={run.data.ok ? "text-feedback-positive" : "text-feedback-critical"}>
            {run.data.ok ? "OK" : "Error response"}
          </Text>
          <pre className="console-output">{run.data.text}</pre>
        </Section>
      )}
    </Page>
  );
}
