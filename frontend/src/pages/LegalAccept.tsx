import { Button, Checkbox, InlineNotice, Stack, Text } from "@discord-mana/components";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router";

import { api, errorMessage } from "../api/client.ts";
import { keys, useLegal, useSession } from "../api/hooks.ts";
import { DeleteAccountSection } from "../components/DeleteAccountSection.tsx";
import { ErrorNotice, Loading, Page, Section } from "../components/ui.tsx";

export function LegalAcceptPage() {
  const session = useSession();
  const legal = useLegal();
  const navigate = useNavigate();
  const client = useQueryClient();
  const [accepted, setAccepted] = useState(false);

  useEffect(() => {
    if (session.data?.legal_accepted === true) {
      void navigate("/", { replace: true });
    }
  }, [session.data?.legal_accepted, navigate]);

  const submit = useMutation({
    mutationFn: api.acceptLegal,
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: keys.session });
      await navigate("/", { replace: true });
    },
  });

  return (
    <Page title="Terms & Privacy">
      {legal.isPending ? (
        <Loading />
      ) : legal.isError ? (
        <ErrorNotice error={legal.error} onRetry={() => void legal.refetch()} />
      ) : (
        <Section
          title="Review and accept before continuing"
          description={`Terms v${legal.data.terms_version} · Privacy Policy v${legal.data.privacy_version}`}
        >
          <Stack gap={16}>
            <Text variant="body-sm/normal">
              Please read our <Link to="/terms">Terms of Service</Link> and <Link to="/privacy">Privacy Policy</Link>{" "}
              before using Profile Store. If either policy changes, you need to review and accept the current versions
              again to keep using your account.
            </Text>
            <Checkbox
              label="I have read and accept the Terms of Service and Privacy Policy."
              checked={accepted}
              onChange={setAccepted}
            />
            {submit.isError && <InlineNotice type="critical" message={errorMessage(submit.error)} />}
            <div>
              <Button
                text="Continue"
                disabled={!accepted}
                loading={submit.isPending}
                onClick={() => submit.mutate()}
              />
            </div>
          </Stack>
        </Section>
      )}
      {session.data?.user != null && <DeleteAccountSection beforeAcceptance />}
    </Page>
  );
}
