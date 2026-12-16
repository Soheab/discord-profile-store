import { InlineNotice } from "@discord-mana/components";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router";

import { api, errorMessage } from "../api/client.ts";
import { ConfirmButton, Section } from "./ui.tsx";

export function DeleteAccountSection({ beforeAcceptance = false }: { beforeAcceptance?: boolean }) {
  const client = useQueryClient();
  const navigate = useNavigate();
  const deleteAccount = useMutation({
    mutationFn: api.deleteAccount,
    onSuccess: async () => {
      client.clear();
      await navigate("/", { replace: true });
    },
  });

  return (
    <Section
      collapsible={!beforeAcceptance}
      title="Delete account"
      description={beforeAcceptance
        ? "You can delete your account and its saved data without accepting the policies."
        : "Delete your Profile Store account, saved snapshots, server layouts, sessions, and connected token."}
    >
      <ConfirmButton
        text="Delete my account"
        confirmText="This permanently deletes your account and saved snapshots. It cannot be undone."
        loading={deleteAccount.isPending}
        onConfirm={() => deleteAccount.mutate()}
      />
      {deleteAccount.isError && <InlineNotice type="critical" message={errorMessage(deleteAccount.error)} />}
    </Section>
  );
}
